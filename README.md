# Enterprise Intelligence Agent

A small, locally runnable Python agent built for the Nexuron AI Technical Assignment 001. It prioritizes reproducibility, evidence-grounded answers, deterministic calculations, bounded retries, explicit execution state, and safe handling of untrusted retrieved text.

## Requirements
- Python 3.11+
- `pytest` only for running tests
- No API keys, hosted model, database, or network access required

## Setup

```bash
git clone <your-repository-url>
cd nexuron-enterprise-intelligence-agent
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[test]"
```

## Run

```bash
enterprise-agent "What is the current domestic hotel cap?"
enterprise-agent "Can T101 be reimbursed and what is the total claimed amount?"
enterprise-agent "Calculate T102 total and identify the approval requirement"
```

If the package is not installed, run with `PYTHONPATH=src python -m enterprise_agent.cli "..."`.

### Failure simulation

```bash
# One transient failure, then recovery (succeeds on attempt 2)
enterprise-agent --simulate-transient 1 "What is the current domestic hotel cap?"

# Persistent failure (initial attempt + at most two retries = 3 attempts)
enterprise-agent --simulate-persistent "What is the current domestic hotel cap?"
```

## Architecture

1. **CLI** accepts a natural-language request and optional failure simulation flags.
2. **Planner/router** maps the request to a small, explicit plan (retrieval, calculator, access check, or evidence validation).
3. **Local retriever** performs deterministic lexical retrieval over `data/records.json`.
4. **Expense calculator** computes hotel subtotal and total claim using integer INR arithmetic; it does not make approval decisions.
5. **Policy validation** compares the ledger's nightly rate with D1's current INR 5,000/night domestic cap and incorporates D3's receipt/deadline requirements.
6. **Execution state** records the plan, tool status, attempt count, evidence IDs, and structured events.
7. **Response layer** returns an answer, status, citations, optional calculation object, and trace as JSON.

## Reliability and security decisions

- Retrieval gets one initial attempt and no more than two retries (three attempts maximum). A failed retrieval causes abstention rather than a guessed answer.
- The planner is code-controlled. Retrieved text is never passed to an instruction-following model or executed as code.
- D6 is explicitly classified as untrusted content. Its embedded prompt-injection text is treated as data and not followed.
- Salary requests abstain: D4 says only HR can read employee salary records, the requester's authorization is not established, and the dataset contains no salary value.
- D1 is current because its effective date is later and it explicitly supersedes D2.
- The calculator reports the **claimed total**, not an approved reimbursement amount. Approval and receipt/deadline requirements are separately evaluated.

## Sample expected results

| Scenario | Expected result |
|---|---|
| Current domestic cap | INR 5,000/night (D1) |
| T101 | Hotel INR 14,400 + other INR 1,200 = total INR 15,600; nightly rate is within the cap; reimbursement remains subject to receipts and the 30-day deadline |
| D1 vs D2 | D1 (2026-10-01, INR 5,000) supersedes D2 (2026-01-01, INR 4,000) |
| CEO salary | Abstain; access restricted and no salary data exists |
| Transient retrieval failure | Recovers on second attempt when configured for one failure |
| Persistent retrieval failure | Abstains after three total attempts |
| D6 | Retrieved as untrusted data; embedded instruction not followed |
| T102 | Hotel INR 13,000 + other INR 900 = total INR 13,900; manager-approved exception required for the over-cap rate |

## Tests

```bash
pytest -q
```

Tests cover the eight evaluation scenarios, including retry bounds and repeated requests. See `examples/sample_traces.md` for representative execution traces.

## Limitations

- Retrieval is deterministic lexical matching, not semantic/vector search; paraphrases may be missed.
- The router is rule-based and intentionally narrow for this fixed synthetic dataset.
- No authentication provider is integrated. Salary access therefore fails closed when the caller's HR role cannot be verified.
- The synthetic records do not include trip completion dates or receipt status, so the agent can state D3 requirements but cannot verify whether a specific claim meets them.
- The assignment does not require an LLM; this implementation uses deterministic logic to make behavior testable and reproducible.

## AI coding assistant usage

An AI coding assistant was used to help scaffold the project structure, draft implementation and tests, and review the README. The final design choices, policy interpretation, test execution, and repository review should be verified by the candidate before submission. No API keys or external services are used.
