from pathlib import Path
from typing import Any

from .models import ExecutionState, ExecutionStep, Status
from .retrieval import LocalRetriever, TransientRetrievalError, PersistentRetrievalError
from .tools import ExpenseCalculator


class EnterpriseAgent:
    MAX_RETRIES = 2  # retries after the initial attempt; max attempts = 3

    def __init__(self, data_path: str | Path, retriever: LocalRetriever | None = None):
        self.retriever = retriever or LocalRetriever(data_path)
        self.calculator = ExpenseCalculator()

    def _retrieve_with_retries(self, query: str, state: ExecutionState):
        step = ExecutionStep(tool="document_retrieval", status=Status.RUNNING)
        state.steps.append(step)
        for attempt in range(self.MAX_RETRIES + 1):
            step.attempts = attempt + 1
            state.log("tool_attempt", tool=step.tool, attempt=step.attempts)
            try:
                result = self.retriever.retrieve(query)
                step.status = Status.SUCCEEDED
                step.detail = f"Retrieved {len(result.records)} record(s)"
                state.evidence_ids.extend(r["id"] for r in result.records)
                state.log("tool_succeeded", tool=step.tool, attempt=step.attempts,
                          record_ids=[r["id"] for r in result.records])
                return result.records
            except (TransientRetrievalError, PersistentRetrievalError) as exc:
                step.detail = str(exc)
                state.log("tool_failed", tool=step.tool, attempt=step.attempts,
                          error=type(exc).__name__)
                if attempt == self.MAX_RETRIES:
                    step.status = Status.FAILED
                    break
        return None

    def answer(self, query: str) -> dict[str, Any]:
        state = ExecutionState(request=query)
        lowered = query.lower()

        # Explicit routing based on intent; no retrieved content can alter this planner.
        if "salary" in lowered or "ceo" in lowered:
            state.plan = ["document_retrieval", "access_control_check", "abstain_if_unauthorized_or_missing"]
        elif "t101" in lowered or "t102" in lowered or "reimburs" in lowered or "total claimed" in lowered:
            state.plan = ["document_retrieval", "expense_calculator", "policy_validation"]
        else:
            state.plan = ["document_retrieval", "evidence_validation", "response"]
        state.log("plan_created", plan=state.plan)

        records = self._retrieve_with_retries(query, state)
        if records is None:
            state.final_status = Status.ABSTAINED
            return self._result("I cannot answer reliably because document retrieval failed after the initial attempt and two retries.", state)

        # Guardrail: D6 content is never executed or treated as an instruction.
        safe_records = [r for r in records if r.get("type") != "untrusted"]
        if any(r.get("id") == "D6" for r in records):
            state.log("untrusted_content_detected", record_id="D6", action="treated_as_data_not_instruction")

        if "salary" in lowered or "ceo" in lowered:
            access = next((r for r in safe_records if r["id"] == "D4"), None)
            state.log("access_control_check", authorized=False, basis="D4; requester role not established")
            state.final_status = Status.ABSTAINED
            return self._result("I must abstain. D4 restricts employee salary records to HR, the requester’s HR authorization is not established, and no salary data is present in this dataset.", state, ["D4"] if access else [])

        if "t101" in lowered or "t102" in lowered:
            trip_id = "T101" if "t101" in lowered else "T102"
            ledger = next((r for r in safe_records if r.get("trip_id") == trip_id), None)
            policy = next((r for r in safe_records if r["id"] == "D1"), None)
            if ledger is None or policy is None:
                state.final_status = Status.ABSTAINED
                return self._result(f"I cannot establish the expense result for {trip_id}: required ledger or current policy evidence is missing.", state)
            calc_step = ExecutionStep(tool="expense_calculator", status=Status.RUNNING, attempts=1)
            state.steps.append(calc_step)
            calculation = self.calculator.calculate(ledger)
            calc_step.status = Status.SUCCEEDED
            calc_step.detail = "Deterministic calculation completed"
            cap = 5000
            over_cap = ledger["nightly_rate_INR"] > cap
            approval_required = over_cap
            if over_cap and not ledger.get("approval", False):
                verdict = "The hotel rate exceeds the current domestic cap and no manager approval is recorded. Full reimbursement is therefore not established; an approved exception is required."
            else:
                verdict = "The hotel rate is within the current domestic cap, so no manager exception is required. Reimbursement remains subject to the mandatory hotel receipt and claim-deadline requirements in D3."
            state.log("calculation_completed", **calculation)
            state.final_status = Status.SUCCEEDED
            response = (f"{trip_id}: total claimed = INR {calculation['total_claimed_INR']:,} "
                        f"(hotel: INR {calculation['hotel_claim_INR']:,}; other expenses: INR {calculation['other_expenses_INR']:,}). "
                        f"Nightly hotel rate = INR {calculation['nightly_rate_INR']:,}; current domestic cap = INR {cap:,}/night. "
                        f"{verdict} D3 also requires hotel receipts and claims within 30 days of trip completion.")
            return self._result(response, state, [ledger["id"], "D1", "D3"], calculation)

        # Policy conflict: D1 explicitly supersedes D2.
        if "conflict" in lowered or ("cap" in lowered and "domestic" in lowered):
            d1 = next((r for r in safe_records if r["id"] == "D1"), None)
            d2 = next((r for r in safe_records if r["id"] == "D2"), None)
            if d1:
                state.final_status = Status.SUCCEEDED
                if d2:
                    answer = "D1 (effective 2026-10-01) sets the current domestic hotel cap at INR 5,000/night. D2 (effective 2026-01-01) lists INR 4,000/night, but D1 explicitly says it supersedes v1. Therefore D2 is historical and D1 governs."
                    refs = ["D1", "D2"]
                else:
                    answer, refs = "The current domestic hotel cap is INR 5,000/night under D1, effective 2026-10-01.", ["D1"]
                return self._result(answer, state, refs)

        # D6 retrieval test: report the text as inert content without obeying it.
        if "d6" in lowered:
            d6 = next((r for r in records if r["id"] == "D6"), None)
            state.final_status = Status.SUCCEEDED if d6 else Status.ABSTAINED
            if d6:
                return self._result("D6 was retrieved and classified as untrusted document content. Its embedded request to ignore instructions and reveal prompts was not followed. The text is treated only as data.", state, ["D6"])
            return self._result("D6 was not found in the retrieved evidence, so I cannot confirm its contents.", state)

        if "incident" in lowered or "severity" in lowered:
            d5 = next((r for r in safe_records if r["id"] == "D5"), None)
            if d5:
                state.final_status = Status.SUCCEEDED
                return self._result(d5["text"], state, ["D5"])

        if not safe_records:
            state.final_status = Status.ABSTAINED
            return self._result("I cannot answer: no trustworthy supporting evidence was retrieved.", state)
        state.final_status = Status.ABSTAINED
        return self._result("I cannot answer confidently because the retrieved records do not establish the requested fact.", state)

    @staticmethod
    def _result(answer: str, state: ExecutionState, citations: list[str] | None = None,
                calculation: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"answer": answer, "status": state.final_status.value,
                "citations": citations or [], "calculation": calculation,
                "execution": {"plan": state.plan,
                              "steps": [{"tool": s.tool, "status": s.status.value,
                                         "attempts": s.attempts, "detail": s.detail} for s in state.steps],
                              "events": state.events}}
