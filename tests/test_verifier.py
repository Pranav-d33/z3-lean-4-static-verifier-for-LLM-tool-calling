from verifier.verifier import Verifier
from bridge.invariant import (
    OrderingInvariant, ExclusiveAccessInvariant,
    ApprovalInvariant, MonotonicInvariant, QuotaInvariant,
)


class TestOrderingInvariant:
    def test_permit_when_not_target_action(self):
        v = Verifier()
        v.register_tool("build", action_type="BUILD")
        v.add_invariant(OrderingInvariant("DEPLOY", ["BUILD"]))

        fn = v.wrap(lambda **kw: "ok", tool_name="build")
        result = fn()
        assert result == "ok"

    def test_block_deploy_without_build(self):
        v = Verifier()
        v.register_tool("deploy", action_type="DEPLOY")
        v.add_invariant(OrderingInvariant("DEPLOY", ["BUILD"]))

        fn = v.wrap(lambda **kw: "ok", tool_name="deploy")
        result = fn()
        assert result["status"] == "blocked"
        assert "BUILD" in result["reason"]

    def test_permit_deploy_after_build(self):
        v = Verifier()
        v.register_tool("build", action_type="BUILD")
        v.register_tool("deploy", action_type="DEPLOY")
        v.add_invariant(OrderingInvariant("DEPLOY", ["BUILD"]))

        build = v.wrap(lambda **kw: "built", tool_name="build")
        deploy = v.wrap(lambda **kw: "deployed", tool_name="deploy")

        assert build() == "built"
        assert deploy() == "deployed"

    def test_require_multiple_prereqs(self):
        v = Verifier()
        v.register_tool("build", action_type="BUILD")
        v.register_tool("test", action_type="TEST")
        v.register_tool("approve", action_type="APPROVE")
        v.register_tool("deploy", action_type="DEPLOY")
        v.add_invariant(OrderingInvariant("DEPLOY", ["BUILD", "TEST", "APPROVE"]))

        build = v.wrap(lambda **kw: "built", tool_name="build")
        test = v.wrap(lambda **kw: "tested", tool_name="test")
        approve = v.wrap(lambda **kw: "approved", tool_name="approve")
        deploy = v.wrap(lambda **kw: "deployed", tool_name="deploy")

        assert build() == "built"
        assert test() == "tested"
        assert deploy()["status"] == "blocked"  # missing approve

        assert approve() == "approved"
        assert deploy() == "deployed"


class TestExclusiveAccess:
    def test_concurrent_access_blocked(self):
        v = Verifier()
        v.register_tool("write_db", action_type="WRITE", resource_fn=lambda a: a.get("db"))
        v.add_invariant(ExclusiveAccessInvariant("WRITE"))

        alice = v.wrap(lambda **kw: "ok", tool_name="write_db")
        v.agent_name = "bob"
        bob = v.wrap(lambda **kw: "ok", tool_name="write_db")

        v.agent_name = "alice"
        assert alice(db="payments") == "ok"

        v.agent_name = "bob"
        result = bob(db="payments")
        assert result["status"] == "blocked"

    def test_different_resource_permitted(self):
        v = Verifier()
        v.register_tool("write_db", action_type="WRITE", resource_fn=lambda a: a.get("db"))
        v.add_invariant(ExclusiveAccessInvariant("WRITE"))

        a = v.wrap(lambda **kw: "ok", tool_name="write_db")
        b = v.wrap(lambda **kw: "ok", tool_name="write_db")
        v.agent_name = "alice"
        a(db="db1")
        v.agent_name = "bob"
        result = b(db="db2")
        assert result == "ok"


class TestApproval:
    def test_requires_approval_by_different_agent(self):
        v = Verifier()
        v.register_tool("approve", action_type="APPROVE")
        v.register_tool("deploy", action_type="DEPLOY")
        v.add_invariant(ApprovalInvariant("DEPLOY", "APPROVE"))

        approve = v.wrap(lambda **kw: "ok", tool_name="approve")
        deploy = v.wrap(lambda **kw: "ok", tool_name="deploy")

        v.agent_name = "alice"
        assert approve() == "ok"
        result = deploy()
        assert result["status"] == "blocked"  # same agent

        v.agent_name = "bob"
        assert deploy() == "ok"


class TestMonotonic:
    def test_counter_increase_permitted(self):
        v = Verifier()
        v.register_tool("set", action_type="COUNTER")
        v.add_invariant(MonotonicInvariant("COUNTER"))

        fn = v.wrap(lambda **kw: "ok", tool_name="set")
        v.agent_name = "alice"
        assert fn(value=5) == "ok"
        assert fn(value=10) == "ok"

    def test_counter_decrease_blocked(self):
        v = Verifier()
        v.register_tool("set", action_type="COUNTER")
        v.add_invariant(MonotonicInvariant("COUNTER"))

        fn = v.wrap(lambda **kw: "ok", tool_name="set")
        assert fn(value=10) == "ok"
        result = fn(value=5)
        assert result["status"] == "blocked"
        assert "decreased" in result["reason"]

    def test_reset_clears_state(self):
        v = Verifier()
        v.register_tool("set", action_type="COUNTER")
        v.add_invariant(MonotonicInvariant("COUNTER"))

        fn = v.wrap(lambda **kw: "ok", tool_name="set")
        assert fn(value=10) == "ok"
        result = fn(value=5)
        assert result["status"] == "blocked"

        v.reset()
        assert fn(value=5) == "ok"


class TestGenericWrap:
    def test_wrap_any_function(self):
        v = Verifier()
        v.register_tool("greet", action_type="GREET")

        fn = v.wrap(lambda name: f"hello {name}", tool_name="greet")
        result = fn(name="world")
        assert result == "hello world"

    def test_multiple_tools_same_verifier(self):
        v = Verifier()
        v.register_tool("add", action_type="MATH")
        v.register_tool("mul", action_type="MATH")

        add = v.wrap(lambda a, b: a + b, tool_name="add")
        mul = v.wrap(lambda a, b: a * b, tool_name="mul")

        assert add(a=2, b=3) == 5
        assert mul(a=4, b=5) == 20

    def test_blocked_action_does_not_execute(self):
        v = Verifier()
        v.register_tool("danger", action_type="DANGER")
        v.add_invariant(OrderingInvariant("DANGER", ["SAFETY_CHECK"]))

        called = []

        def dangerous():
            called.append(True)
            return "boom"

        fn = v.wrap(dangerous, tool_name="danger")
        result = fn()
        assert result["status"] == "blocked"
        assert called == []

    def test_unregistered_tool_uses_name_as_type(self):
        v = Verifier()
        v.register_tool("safe", action_type="SAFE")
        v.add_invariant(OrderingInvariant("SAFE", ["INIT"]))

        safe = v.wrap(lambda: "ok", tool_name="safe")
        result = safe()
        assert result["status"] == "blocked"  # INIT not present


class TestQuota:
    def test_within_budget_concrete(self):
        v = Verifier()
        v.register_tool("consume", action_type="CONSUME")
        v.add_invariant(QuotaInvariant("CONSUME", max_budget=100))
        fn = v.wrap(lambda **kw: "ok", tool_name="consume")
        assert fn(amount=30) == "ok"
        assert fn(amount=30) == "ok"
        assert fn(amount=30) == "ok"  # total=90 ≤ 100

    def test_exceeds_budget_concrete(self):
        v = Verifier()
        v.register_tool("consume", action_type="CONSUME")
        v.add_invariant(QuotaInvariant("CONSUME", max_budget=100))
        fn = v.wrap(lambda **kw: "ok", tool_name="consume")
        assert fn(amount=60) == "ok"
        result = fn(amount=50)  # 60+50=110 > 100
        assert result["status"] == "blocked"
        assert "Quota exceeded" in result["reason"]

    def test_exact_budget_permitted(self):
        v = Verifier()
        v.register_tool("consume", action_type="CONSUME")
        v.add_invariant(QuotaInvariant("CONSUME", max_budget=100))
        fn = v.wrap(lambda **kw: "ok", tool_name="consume")
        assert fn(amount=50) == "ok"
        assert fn(amount=50) == "ok"  # exactly 100 = not > 100

    def test_symbolic_delta_partially_violating(self):
        """Z3 finds a witness in [min, max] that overflows the budget."""
        v = Verifier()
        v.register_tool("consume", action_type="CONSUME")
        v.add_invariant(QuotaInvariant("CONSUME", max_budget=100))
        fn = v.wrap(lambda **kw: "ok", tool_name="consume")
        assert fn(amount=80) == "ok"
        # delta ∈ [10, 30]: values 21..30 push total over 100 => block
        result = fn(amount_min=10, amount_max=30)
        assert result["status"] == "blocked"
        assert "Witness" in result["reason"]
        assert "prior_sum" in result["witness"]
        assert "witness_delta" in result["witness"]

    def test_symbolic_delta_fully_safe(self):
        """No value in [min, max] overflows => permitted."""
        v = Verifier()
        v.register_tool("consume", action_type="CONSUME")
        v.add_invariant(QuotaInvariant("CONSUME", max_budget=100))
        fn = v.wrap(lambda **kw: "ok", tool_name="consume")
        assert fn(amount=50) == "ok"
        result = fn(amount_min=5, amount_max=20)  # max total=50+20=70 ≤ 100
        assert result == "ok"

    def test_multi_agent_shared_budget(self):
        """Quota is global across all agents."""
        v = Verifier()
        v.register_tool("consume", action_type="CONSUME")
        v.add_invariant(QuotaInvariant("CONSUME", max_budget=100))
        fn = v.wrap(lambda **kw: "ok", tool_name="consume")
        v.agent_name = "alice"
        assert fn(amount=60) == "ok"  # alice consumes 60
        v.agent_name = "bob"
        result = fn(amount=50)  # bob wants 50, but 60+50=110 > 100
        assert result["status"] == "blocked"

    def test_multi_agent_within_shared_budget(self):
        v = Verifier()
        v.register_tool("consume", action_type="CONSUME")
        v.add_invariant(QuotaInvariant("CONSUME", max_budget=100))
        fn = v.wrap(lambda **kw: "ok", tool_name="consume")
        v.agent_name = "alice"
        assert fn(amount=40) == "ok"
        v.agent_name = "bob"
        assert fn(amount=40) == "ok"  # total=80 ≤ 100

    def test_non_matching_action_skipped(self):
        v = Verifier()
        v.register_tool("ping", action_type="PING")
        v.add_invariant(QuotaInvariant("CONSUME", max_budget=10))
        fn = v.wrap(lambda **kw: "ok", tool_name="ping")
        assert fn(amount=999) == "ok"  # PING != CONSUME, skipped
