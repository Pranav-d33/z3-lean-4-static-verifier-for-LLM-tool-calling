from dataclasses import dataclass, field
from typing import Any

@dataclass
class PlanStep:
    action_type: str
    agent: str | None = None
    resource: str | None = None
    args: dict[str, Any] = field(default_factory=dict)
    symbolic_ranges: dict[str, tuple[float, float]] = field(default_factory=dict)

@dataclass
class Plan:
    steps: list[PlanStep]
