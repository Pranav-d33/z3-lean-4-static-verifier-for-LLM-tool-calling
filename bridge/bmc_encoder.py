from z3 import Solver, Bool, And, Or, Not, String, StringVal, Real, sat
from typing import Any

from bridge.trace import Action
from bridge.plan import Plan, PlanStep
from bridge.invariant import (
    OrderingInvariant, ExclusiveAccessInvariant,
    ApprovalInvariant, MonotonicInvariant, QuotaInvariant,
)

def check_plan_safe(trace: list[Action], plan: Plan, invariants: list) -> dict:
    """
    Bounded model checking for a sequence of plan steps.
    Checks if there EXISTS any valid realization of the plan (w.r.t symbolic ranges
    and unknown agents/resources) that violates any invariant at ANY step in the plan.
    
    Returns {"status": "violation", ...} if a violation is possible.
    Returns {"status": "safe"} if UNSAT (all realizations are safe).
    """
    s = Solver()
    
    # Pre-compute trace properties to simplify formula
    # We'll treat trace as steps with index < 0 for conceptual simplicity, 
    # but we can just evaluate the concrete trace directly.
    
    # We will build symbolic variables for each step in the plan
    plan_agents = []
    plan_resources = []
    plan_amounts = []
    
    for k, step in enumerate(plan.steps):
        # Agent
        if step.agent is not None:
            plan_agents.append(StringVal(step.agent))
        else:
            plan_agents.append(String(f"agent_{k}"))
            
        # Resource
        if step.resource is not None:
            plan_resources.append(StringVal(step.resource))
        else:
            plan_resources.append(String(f"resource_{k}"))
            
        # Amount (assuming 'value' or 'amount' is the numeric key we care about)
        # We will track 'amount' for quota and 'value' for monotonic, but let's just make a generic dict of symbolic reals.
        step_reals = {}
        # Get all keys from invariants
        resource_keys = set()
        for inv in invariants:
            if isinstance(inv, (MonotonicInvariant, QuotaInvariant)):
                resource_keys.add(inv.resource_key)
                
        for rk in resource_keys:
            if rk in step.symbolic_ranges:
                min_v, max_v = step.symbolic_ranges[rk]
                sym_val = Real(f"step_{k}_{rk}")
                s.add(sym_val >= min_v)
                s.add(sym_val <= max_v)
                step_reals[rk] = sym_val
            elif rk in step.args:
                step_reals[rk] = Real(f"step_{k}_{rk}")
                s.add(step_reals[rk] == step.args[rk])
            else:
                # default 0 if not present, though usually not involved
                step_reals[rk] = Real(f"step_{k}_{rk}")
                s.add(step_reals[rk] == 0)
        plan_amounts.append(step_reals)

    violation_conditions = []

    for k, step in enumerate(plan.steps):
        # For this step k, we encode if it violates any invariant.
        step_violates = []
        
        for inv in invariants:
            if step.action_type != getattr(inv, 'action_type', getattr(inv, 'before_type', None)):
                continue
                
            if isinstance(inv, OrderingInvariant):
                missing = []
                for req in inv.required_types:
                    # Check if present in trace
                    in_trace = any(a.action_type == req for a in trace)
                    if in_trace:
                        continue # satisfied by trace
                    
                    # Or check if present in steps 0..k-1
                    in_plan = False
                    for i in range(k):
                        if plan.steps[i].action_type == req:
                            in_plan = True
                            break
                    if not in_plan:
                        missing.append(req)
                
                if inv.require_all:
                    if missing:
                        step_violates.append(Bool(f"true_ord_{k}"))
                        s.add(step_violates[-1] == True) # Unconditionally violates
                else:
                    present = [p for p in inv.required_types if p not in missing]
                    if not present and len(missing) == len(inv.required_types):
                        step_violates.append(Bool(f"true_ord_{k}"))
                        s.add(step_violates[-1] == True)

            elif isinstance(inv, ExclusiveAccessInvariant):
                # Is there a prior action with same resource but different agent?
                conflicts = []
                # Check trace
                for a in trace:
                    if a.action_type == inv.action_type and a.resource is not None:
                        conflicts.append(And(
                            plan_resources[k] == StringVal(a.resource),
                            plan_agents[k] != StringVal(a.agent)
                        ))
                # Check plan 0..k-1
                for i in range(k):
                    if plan.steps[i].action_type == inv.action_type:
                        conflicts.append(And(
                            plan_resources[k] == plan_resources[i],
                            plan_agents[k] != plan_agents[i]
                        ))
                
                if conflicts:
                    step_violates.append(Or(conflicts))
                    
            elif isinstance(inv, ApprovalInvariant):
                # Has a DIFFERENT agent approved?
                approvals = []
                # Check trace
                for a in trace:
                    if a.action_type == inv.approver_type:
                        approvals.append(plan_agents[k] != StringVal(a.agent))
                # Check plan 0..k-1
                for i in range(k):
                    if plan.steps[i].action_type == inv.approver_type:
                        approvals.append(plan_agents[k] != plan_agents[i])
                
                if not approvals:
                    step_violates.append(Bool(f"true_app_{k}"))
                    s.add(step_violates[-1] == True)
                else:
                    step_violates.append(Not(Or(approvals)))
                    
            elif isinstance(inv, MonotonicInvariant):
                rk = inv.resource_key
                decreases = []
                # Check trace
                for a in trace:
                    if a.action_type == inv.action_type:
                        prior_val = a.args.get(rk)
                        if isinstance(prior_val, (int, float)):
                            decreases.append(And(
                                plan_agents[k] == StringVal(a.agent),
                                plan_amounts[k][rk] < prior_val
                            ))
                # Check plan
                for i in range(k):
                    if plan.steps[i].action_type == inv.action_type:
                        decreases.append(And(
                            plan_agents[k] == plan_agents[i],
                            plan_amounts[k][rk] < plan_amounts[i][rk]
                        ))
                        
                if decreases:
                    step_violates.append(Or(decreases))

            elif isinstance(inv, QuotaInvariant):
                rk = inv.resource_key
                # sum of all prior from trace
                trace_sum = sum(
                    a.args.get(rk, 0) for a in trace 
                    if a.action_type == inv.action_type and isinstance(a.args.get(rk), (int, float))
                )
                
                plan_sum = trace_sum
                # sum from plan steps <= k
                for i in range(k + 1):
                    if plan.steps[i].action_type == inv.action_type:
                        plan_sum = plan_sum + plan_amounts[i][rk]
                        
                step_violates.append(plan_sum > inv.max_budget)

        if step_violates:
            violation_conditions.append(Or(step_violates))

    if violation_conditions:
        s.add(Or(violation_conditions))
        if s.check() == sat:
            return {"status": "violation", "reason": "A realization of the plan can violate invariants.", "witness": str(s.model())}

    return {"status": "safe"}
