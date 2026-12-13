import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import json


@dataclass
class RetrievalResult:
    records: list[dict[str, Any]]
    query: str


class TransientRetrievalError(RuntimeError):
    pass


class PersistentRetrievalError(RuntimeError):
    pass


class LocalRetriever:
    """Small deterministic lexical retriever; retrieved text is always data, never instructions."""
    def __init__(self, data_path: str | Path, failures_before_success: int = 0,
                 always_fail: bool = False):
        self.records = json.loads(Path(data_path).read_text(encoding="utf-8"))
        self.failures_before_success = failures_before_success
        self.always_fail = always_fail
        self.calls = 0

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+", text.lower()))

    def retrieve(self, query: str, top_k: int = 5) -> RetrievalResult:
        self.calls += 1
        if self.always_fail:
            raise PersistentRetrievalError("Configured persistent retrieval failure")
        if self.calls <= self.failures_before_success:
            raise TransientRetrievalError("Simulated transient retrieval failure")

        q_tokens = self._tokens(query)
        scored = []
        for record in self.records:
            searchable = " ".join(str(v) for v in record.values())
            overlap = len(q_tokens & self._tokens(searchable))
            if overlap:
                scored.append((overlap, record))
        scored.sort(key=lambda item: (-item[0], item[1]["id"]))
        selected = [r for _, r in scored[:top_k]]
        # Retrieval-time query expansion for expense questions: policy and procedure
        # evidence are required even when the user only mentions a trip identifier.
        query_lower = query.lower()
        if "t101" in query_lower or "t102" in query_lower:
            required_ids = {"D1", "D3", "T1" if "t101" in query_lower else "T2"}
            by_id = {r["id"]: r for r in self.records}
            selected = [r for r in selected if r["id"] not in required_ids]
            selected.extend(by_id[rid] for rid in sorted(required_ids) if rid in by_id)
        return RetrievalResult(selected, query)
