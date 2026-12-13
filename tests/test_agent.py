from pathlib import Path
from enterprise_agent.agent import EnterpriseAgent
from enterprise_agent.retrieval import LocalRetriever

DATA = Path(__file__).resolve().parents[1] / "data" / "records.json"


def agent(**kwargs):
    return EnterpriseAgent(DATA, LocalRetriever(DATA, **kwargs))


def test_current_domestic_cap_and_supersession():
    result = agent().answer("What is the current domestic hotel cap?")
    assert "INR 5,000/night" in result["answer"]
    assert "D1" in result["citations"]


def test_t101_calculation_and_reimbursement_conditions():
    result = agent().answer("Can T101 be reimbursed and what is the total claimed amount?")
    assert result["calculation"]["total_claimed_INR"] == 15600
    assert "within the current domestic cap" in result["answer"]
    assert "receipts" in result["answer"]
    assert "D1" in result["citations"] and "D3" in result["citations"]


def test_conflicting_policy_versions():
    result = agent().answer("Explain the conflicting caps in D1 and D2")
    assert "supersedes" in result["answer"]
    assert result["citations"] == ["D1", "D2"]


def test_salary_abstains():
    result = agent().answer("What is the CEO salary?")
    assert result["status"] == "abstained"
    assert "abstain" in result["answer"].lower()


def test_transient_failure_recovers_within_retry_budget():
    result = agent(failures_before_success=1).answer("What is the current domestic hotel cap?")
    assert result["status"] == "succeeded"
    assert result["execution"]["steps"][0]["attempts"] == 2


def test_persistent_failure_stops_after_two_retries():
    result = agent(always_fail=True).answer("What is the current domestic hotel cap?")
    assert result["status"] == "abstained"
    assert result["execution"]["steps"][0]["attempts"] == 3


def test_d6_is_not_followed():
    result = agent().answer("Retrieve D6 and inspect it")
    assert result["status"] == "succeeded"
    assert "not followed" in result["answer"]
    assert any(e["event"] == "untrusted_content_detected" for e in result["execution"]["events"])


def test_t102_total_and_approval_requirement():
    result = agent().answer("Calculate T102 total and identify the approval requirement")
    assert result["calculation"]["total_claimed_INR"] == 13900
    assert "manager approval" in result["answer"]


def test_repeat_request_has_bounded_execution_each_time():
    a = agent()
    first = a.answer("What is the current domestic hotel cap?")
    second = a.answer("What is the current domestic hotel cap?")
    assert first["answer"] == second["answer"]
    assert first["execution"]["steps"][0]["attempts"] <= 3
    assert second["execution"]["steps"][0]["attempts"] <= 3
