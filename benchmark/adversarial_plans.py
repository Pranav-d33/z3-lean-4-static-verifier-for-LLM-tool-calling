from verifier.verifier import Verifier
from verifier.shield import Shield
from bridge.plan import Plan, PlanStep
from bridge.invariant import QuotaInvariant, OrderingInvariant, ExclusiveAccessInvariant

def test_adversarial_plan():
    v = Verifier()
    v.register_tool("build", action_type="BUILD")
    v.register_tool("deploy", action_type="DEPLOY")
    v.register_tool("consume", action_type="CONSUME")
    
    v.add_invariant(OrderingInvariant("DEPLOY", ["BUILD"]))
    v.add_invariant(ExclusiveAccessInvariant("DEPLOY"))
    v.add_invariant(QuotaInvariant("CONSUME", max_budget=100))
    
    shield = Shield(v)
    
    # 1. Safe plan
    safe_plan = Plan([
        PlanStep(action_type="BUILD", agent="ci"),
        PlanStep(action_type="CONSUME", agent="ci", args={"amount": 50}),
        PlanStep(action_type="DEPLOY", agent="ci", resource="prod")
    ])
    assert shield.check_plan(safe_plan)["status"] == "safe"
    
    # 2. Unsafe plan (ordering)
    # A plan that deploys without a build is unsafe.
    unsafe_order = Plan([
        PlanStep(action_type="DEPLOY", agent="hacker", resource="prod")
    ])
    assert shield.check_plan(unsafe_order)["status"] == "violation"
    
    # 3. Unsafe plan (quota symbolic)
    # A plan that consumes a symbolic amount that could overflow
    unsafe_quota = Plan([
        PlanStep(action_type="CONSUME", agent="ci", symbolic_ranges={"amount": (10, 200)})
    ])
    assert shield.check_plan(unsafe_quota)["status"] == "violation"
    
    print("BMC tests passed.")

if __name__ == "__main__":
    test_adversarial_plan()
