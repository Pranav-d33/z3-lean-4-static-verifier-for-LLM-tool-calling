from verifier.verifier import Verifier
from bridge.plan import Plan
from bridge.bmc_encoder import check_plan_safe

class Shield:
    def __init__(self, verifier: Verifier):
        self.verifier = verifier

    def check_plan(self, plan: Plan) -> dict:
        """
        Takes a K-step plan and runs BMC over all K steps to verify
        if there's any realization of the plan that could violate the invariants.
        """
        return check_plan_safe(self.verifier.trace, plan, self.verifier.invariants)
