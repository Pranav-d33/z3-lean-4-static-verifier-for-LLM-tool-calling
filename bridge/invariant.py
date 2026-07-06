from dataclasses import dataclass, field


@dataclass(frozen=True)
class OrderingInvariant:
    before_type: str
    required_types: list[str]
    require_all: bool = True

    def __post_init__(self):
        assert self.required_types, "must require at least one prior action type"


@dataclass(frozen=True)
class ExclusiveAccessInvariant:
    action_type: str


@dataclass(frozen=True)
class ApprovalInvariant:
    action_type: str
    approver_type: str


@dataclass(frozen=True)
class MonotonicInvariant:
    action_type: str
    resource_key: str = "value"


@dataclass(frozen=True)
class QuotaInvariant:
    """Bounded resource consumption across all agents (shared budget).

    Concrete case: blocks when sum(prior) + amount > max_budget.
    Symbolic case: if the action carries 'amount_min'/'amount_max' instead of
    a concrete 'amount', Z3 asks whether ANY value delta in [min, max] can push
    the running total over max_budget.  This is where Z3's LIA/LRA decision
    procedure does genuine work that a Python sum() + comparison cannot do for
    symbolic inputs.
    """
    action_type: str          # e.g. "CONSUME", "API_CALL", "TOKEN_USE"
    resource_key: str = "amount"  # key in action.args holding the consumption
    max_budget: float = 1000.0    # global cap shared across all agents
