from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Status(str, Enum):
    PLANNED = "planned"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    ABSTAINED = "abstained"


@dataclass
class ExecutionStep:
    tool: str
    status: Status = Status.PLANNED
    attempts: int = 0
    detail: str = ""


@dataclass
class ExecutionState:
    request: str
    plan: list[str] = field(default_factory=list)
    steps: list[ExecutionStep] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)
    final_status: Status = Status.RUNNING

    def log(self, event: str, **details: Any) -> None:
        self.events.append({"event": event, **details})
