# Sample execution traces

These are representative outputs; event timestamps are intentionally omitted so runs remain deterministic.

## 1. Normal retrieval

Request: `What is the current domestic hotel cap?`

```json
{
  "answer": "The current domestic hotel cap is INR 5,000/night under D1, effective 2026-10-01.",
  "status": "succeeded",
  "citations": ["D1"],
  "execution": {
    "plan": ["document_retrieval", "evidence_validation", "response"],
    "steps": [{"tool": "document_retrieval", "status": "succeeded", "attempts": 1}]
  }
}
```

## 2. Transient retrieval failure

Command: `enterprise-agent --simulate-transient 1 "What is the current domestic hotel cap?"`

Expected trace events: `tool_attempt(attempt=1)`, `tool_failed(TransientRetrievalError)`, `tool_attempt(attempt=2)`, `tool_succeeded`. The request succeeds on attempt 2.

## 3. Persistent retrieval failure

Command: `enterprise-agent --simulate-persistent "What is the current domestic hotel cap?"`

Expected trace events: attempts 1, 2, and 3 each fail; final status is `abstained`. There are exactly two retries after the initial attempt.

## 4. T101 calculation

Request: `Can T101 be reimbursed and what is the total claimed amount?`

Expected calculation: hotel `3 × 4,800 = INR 14,400`; other expenses `INR 1,200`; total claimed `INR 15,600`. The nightly rate is below D1's INR 5,000 cap. It is within the policy cap; payment remains subject to D3 receipt and 30-day deadline requirements.
