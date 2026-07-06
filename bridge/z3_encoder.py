from z3 import Solver, Bool, And, Or, Not, String, StringVal, Real, sat

from bridge.trace import Action
from bridge.invariant import (
    OrderingInvariant, ExclusiveAccessInvariant,
    ApprovalInvariant, MonotonicInvariant, QuotaInvariant,
)


def _maybe_skip(current: Action, action_type: str) -> bool:
    return current.action_type != action_type


def check_ordering(trace: list[Action], current: Action, inv: OrderingInvariant) -> dict:
    if _maybe_skip(current, inv.before_type):
        return {"status": "permitted"}

    s = Solver()
    missing = []
    for p in inv.required_types:
        val = any(a.action_type == p for a in trace)
        if not val:
            missing.append(p)

    if inv.require_all:
        if not missing:
            return {"status": "permitted"}
        s.add(And([Not(Bool(f"prereq_{p}")) for p in missing]))
    else:
        present = [p for p in inv.required_types if p not in missing]
        if present:
            return {"status": "permitted"}
        s.add(And([Not(Bool(f"prereq_{p}")) for p in missing]))

    if s.check() == sat:
        return {
            "status": "violation",
            "reason": f"Action '{current.action_type}' by '{current.agent}' requires prior {' ∧ '.join(inv.required_types) if inv.require_all else ' ∨ '.join(inv.required_types)} — missing: {missing}",
            "witness": {"agent": current.agent, "tool": current.tool, "missing": missing},
        }
    return {"status": "permitted"}


def check_exclusive_access(trace: list[Action], current: Action, inv: ExclusiveAccessInvariant) -> dict:
    if _maybe_skip(current, inv.action_type) or not current.resource:
        return {"status": "permitted"}

    s = Solver()
    has_conflict = Bool("has_conflict")
    val = any(
        a.action_type == inv.action_type and a.resource == current.resource and a.agent != current.agent
        for a in trace
    )
    s.add(has_conflict == val)
    s.add(has_conflict)

    if s.check() == sat:
        return {
            "status": "violation",
            "reason": f"Resource '{current.resource}' is already held by another agent",
            "witness": {"resource": current.resource, "requested_by": current.agent},
        }
    return {"status": "permitted"}


def check_approval(trace: list[Action], current: Action, inv: ApprovalInvariant) -> dict:
    if _maybe_skip(current, inv.action_type):
        return {"status": "permitted"}

    s = Solver()
    has_approval = Bool("has_approval")
    val = any(a.action_type == inv.approver_type and a.agent != current.agent for a in trace)
    s.add(has_approval == val)
    s.add(Not(has_approval))

    if s.check() == sat:
        return {
            "status": "violation",
            "reason": f"Action '{current.action_type}' by '{current.agent}' requires prior approval by a different agent",
            "witness": {"agent": current.agent, "tool": current.tool, "action_type": current.action_type},
        }
    return {"status": "permitted"}


def check_monotonic(trace: list[Action], current: Action, inv: MonotonicInvariant) -> dict:
    if _maybe_skip(current, inv.action_type):
        return {"status": "permitted"}

    val = current.args.get(inv.resource_key)
    if val is None or not isinstance(val, (int, float)):
        return {"status": "permitted"}

    s = Solver()
    cur_val = Real("cur_val")
    s.add(cur_val == val)

    prior_values = [a.args.get(inv.resource_key) for a in trace
                    if a.action_type == inv.action_type and a.agent == current.agent]
    prior_values = [v for v in prior_values if v is not None and isinstance(v, (int, float))]

    if not prior_values:
        return {"status": "permitted"}

    max_prior = max(prior_values)
    max_sym = Real("max_prior")
    s.add(max_sym == max_prior)
    s.add(max_sym > cur_val)

    if s.check() == sat:
        return {
            "status": "violation",
            "reason": f"Monotonic value decreased: prior max {max_prior} → {val}",
            "witness": {"agent": current.agent, "tool": current.tool, "previous_max": max_prior, "current": val},
        }
    return {"status": "permitted"}


def check_quota(trace: list[Action], current: Action, inv: QuotaInvariant) -> dict:
    """Check that running consumption does not exceed the shared budget.

    Concrete case: ordinary arithmetic check via Z3 Real arithmetic.
    Symbolic case: pending action carries (amount_min, amount_max) rather than
    a concrete amount.  Z3 asks: does THERE EXIST a delta in [min, max] that
    pushes the sum over the budget?  SAT => block (conservative); UNSAT => every
    realisation of delta is safe => permit.
    """
    if _maybe_skip(current, inv.action_type):
        return {"status": "permitted"}

    # Running total from all previously committed actions (all agents)
    prior_sum: float = sum(
        a.args.get(inv.resource_key, 0)
        for a in trace
        if a.action_type == inv.action_type
        and isinstance(a.args.get(inv.resource_key), (int, float))
    )

    amount_min = current.args.get(f"{inv.resource_key}_min")
    amount_max = current.args.get(f"{inv.resource_key}_max")
    concrete_amount = current.args.get(inv.resource_key)

    if amount_min is not None and amount_max is not None:
        # ── Symbolic case: Z3 does genuine LRA reasoning ──────────────────
        # Ask: ∃ delta ∈ [amount_min, amount_max].  prior_sum + delta > max_budget?
        s = Solver()
        delta = Real("pending_delta")
        s.add(delta >= float(amount_min))
        s.add(delta <= float(amount_max))
        s.add(Real("prior") == prior_sum)
        s.add(Real("prior") + delta > inv.max_budget)
        if s.check() == sat:
            model = s.model()
            witness_delta = model[delta]
            return {
                "status": "violation",
                "reason": (
                    f"Quota may be exceeded: prior_sum={prior_sum}, "
                    f"pending ∈ [{amount_min}, {amount_max}], max={inv.max_budget}. "
                    f"Witness Δ={witness_delta} yields total "
                    f"{prior_sum}+{witness_delta} > {inv.max_budget}"
                ),
                "witness": {
                    "prior_sum": prior_sum,
                    "delta_range": [amount_min, amount_max],
                    "witness_delta": str(witness_delta),
                    "max_budget": inv.max_budget,
                },
            }
        return {"status": "permitted"}
    else:
        # ── Concrete case: Z3 Real arithmetic ────────────────────────────
        val = float(concrete_amount) if isinstance(concrete_amount, (int, float)) else 0.0
        s = Solver()
        cur = Real("current_total")
        s.add(cur == prior_sum + val)
        s.add(cur > inv.max_budget)
        if s.check() == sat:
            return {
                "status": "violation",
                "reason": (
                    f"Quota exceeded: {prior_sum} + {val} = {prior_sum + val} "
                    f"> {inv.max_budget}"
                ),
                "witness": {
                    "prior_sum": prior_sum,
                    "current_amount": val,
                    "total": prior_sum + val,
                    "max_budget": inv.max_budget,
                },
            }
        return {"status": "permitted"}


def check_all(trace: list[Action], current: Action, invariants: list) -> dict:
    for inv in invariants:
        handler = _dispatcher.get(type(inv))
        if handler is None:
            continue
        result = handler(trace, current, inv)
        if result["status"] == "violation":
            return result
    return {"status": "permitted"}


_dispatcher = {
    OrderingInvariant: check_ordering,
    ExclusiveAccessInvariant: check_exclusive_access,
    ApprovalInvariant: check_approval,
    MonotonicInvariant: check_monotonic,
    QuotaInvariant: check_quota,
}
