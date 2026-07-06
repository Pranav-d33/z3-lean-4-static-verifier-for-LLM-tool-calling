import VeriTool.Trace

def check_ordering_safe (trace : List Action) (x : Action) 
    (target : String) (prereqs : List String) : Bool :=
  x.actionType != target || 
  prereqs.all (fun p => trace.any (fun a => a.actionType == p))

theorem check_ordering_safe_correct (trace : List Action) (x : Action) 
    (target : String) (prereqs : List String) :
    check_ordering_safe trace x target prereqs = true →
    (x.actionType ≠ target ∨ ∀ p ∈ prereqs, has_type_in trace p) := by
  intro h
  unfold check_ordering_safe at h
  rw [Bool.or_eq_true] at h
  rcases h with h_neq | h_all
  · left
    intro h_eq
    rw [h_eq] at h_neq
    simp at h_neq
  · right
    intro p hp
    have h_any : trace.any (fun a => a.actionType == p) = true := by
      exact List.all_eq_true.mp h_all p hp
    rw [List.any_eq_true] at h_any
    rcases h_any with ⟨a, ha_mem, ha_eq⟩
    unfold has_type_in
    exists a
    refine ⟨ha_mem, ?_⟩
    exact eq_of_beq ha_eq

def check_exclusive_access_safe (trace : List Action) (x : Action) 
    (target : String) : Bool :=
  x.actionType != target || (x.resource == none ||
  trace.all (fun a => a.actionType != target || (a.resource == none || 
    (a.resource != x.resource || a.agent == x.agent))))

theorem check_exclusive_access_safe_correct (trace : List Action) (x : Action)
    (target : String) :
    check_exclusive_access_safe trace x target = true →
    (x.actionType ≠ target ∨ x.resource = none ∨ 
     ∀ a ∈ trace, a.actionType = target → a.resource ≠ none → 
     (a.resource ≠ x.resource ∨ a.agent = x.agent)) := by
  intro h
  unfold check_exclusive_access_safe at h
  rw [Bool.or_eq_true] at h
  rcases h with h_neq | h_or2
  · left
    intro h_eq
    rw [h_eq] at h_neq
    simp at h_neq
  · right
    rw [Bool.or_eq_true] at h_or2
    rcases h_or2 with h_none | h_all
    · left
      exact eq_of_beq h_none
    · right
      intro a ha_mem ha_type ha_res
      have h_all_a : (a.actionType != target || (a.resource == none || (a.resource != x.resource || a.agent == x.agent))) = true := by
        exact List.all_eq_true.mp h_all a ha_mem
      rw [Bool.or_eq_true] at h_all_a
      rcases h_all_a with h_a_neq | h_a_or2
      · exfalso
        have : (a.actionType != target) = false := by simp [ha_type]
        rw [this] at h_a_neq
        contradiction
      · rw [Bool.or_eq_true] at h_a_or2
        rcases h_a_or2 with h_a_none | h_a_or4
        · exfalso
          have h_eq_none : a.resource = none := eq_of_beq h_a_none
          exact ha_res h_eq_none
        · rw [Bool.or_eq_true] at h_a_or4
          rcases h_a_or4 with h_neq_res | h_eq_agent
          · left
            intro h_res_eq
            have : (a.resource != x.resource) = false := by simp [h_res_eq]
            rw [this] at h_neq_res
            contradiction
          · right
            exact eq_of_beq h_eq_agent

def check_approval_safe (trace : List Action) (x : Action)
    (target : String) (approver : String) : Bool :=
  x.actionType != target ||
  trace.any (fun a => a.actionType == approver && a.agent != x.agent)

theorem check_approval_safe_correct (trace : List Action) (x : Action)
    (target : String) (approver : String) :
    check_approval_safe trace x target approver = true →
    (x.actionType ≠ target ∨ ∃ b ∈ trace, b.actionType = approver ∧ b.agent ≠ x.agent) := by
  intro h
  unfold check_approval_safe at h
  rw [Bool.or_eq_true] at h
  rcases h with h_neq | h_any
  · left
    intro h_eq
    rw [h_eq] at h_neq
    simp at h_neq
  · right
    rw [List.any_eq_true] at h_any
    rcases h_any with ⟨b, hb_mem, hb_eq⟩
    rw [Bool.and_eq_true] at hb_eq
    rcases hb_eq with ⟨hb_type, hb_agent⟩
    exact ⟨b, hb_mem, eq_of_beq hb_type, fun h_eq => by
      have : (b.agent != x.agent) = false := by simp [h_eq]
      rw [this] at hb_agent
      contradiction⟩

def check_monotonic_safe (trace : List Action) (x : Action) 
    (target : String) : Bool :=
  x.actionType != target ||
  trace.all (fun a => a.actionType != target || (a.agent != x.agent || a.value <= x.value))

theorem check_monotonic_safe_correct (trace : List Action) (x : Action) 
    (target : String) :
    check_monotonic_safe trace x target = true →
    (x.actionType ≠ target ∨ ∀ a ∈ trace, a.actionType = target → a.agent = x.agent → a.value ≤ x.value) := by
  intro h
  unfold check_monotonic_safe at h
  rw [Bool.or_eq_true] at h
  rcases h with h_neq | h_all
  · left
    intro h_eq
    rw [h_eq] at h_neq
    simp at h_neq
  · right
    intro a ha_mem ha_type ha_agent
    have h_all_a : (a.actionType != target || (a.agent != x.agent || (a.value <= x.value : Bool))) = true := by
      exact List.all_eq_true.mp h_all a ha_mem
    rw [Bool.or_eq_true] at h_all_a
    rcases h_all_a with h_a_neq | h_a_or2
    · exfalso
      have : (a.actionType != target) = false := by simp [ha_type]
      rw [this] at h_a_neq
      contradiction
    · rw [Bool.or_eq_true] at h_a_or2
      rcases h_a_or2 with h_a_agent | h_a_val
      · exfalso
        have : (a.agent != x.agent) = false := by simp [ha_agent]
        rw [this] at h_a_agent
        contradiction
      · exact of_decide_eq_true h_a_val

def check_quota_safe (trace : List Action) (x : Action)
    (target : String) (maxBudget : Nat) : Bool :=
  x.actionType != target ||
  decide (total_consumed trace target + x.value ≤ maxBudget)

theorem check_quota_safe_correct (trace : List Action) (x : Action)
    (target : String) (maxBudget : Nat) :
    check_quota_safe trace x target maxBudget = true →
    (x.actionType ≠ target ∨ total_consumed trace target + x.value ≤ maxBudget) := by
  intro h
  unfold check_quota_safe at h
  rw [Bool.or_eq_true] at h
  rcases h with h_neq | h_le
  · left
    intro h_eq
    rw [h_eq] at h_neq
    simp at h_neq
  · right
    exact of_decide_eq_true h_le

theorem check_all_sound (trace : List Action) (x : Action)
    (target : String) (prereqs : List String) (approver : String) (maxBudget : Nat) :
    ordering_invariant trace target prereqs →
    exclusive_access_invariant trace target →
    approval_invariant trace target approver →
    monotonic_invariant trace target →
    quota_invariant trace target maxBudget →
    check_ordering_safe trace x target prereqs = true →
    check_exclusive_access_safe trace x target = true →
    check_approval_safe trace x target approver = true →
    check_monotonic_safe trace x target = true →
    check_quota_safe trace x target maxBudget = true →
    ordering_invariant (trace ++ [x]) target prereqs ∧
    exclusive_access_invariant (trace ++ [x]) target ∧
    approval_invariant (trace ++ [x]) target approver ∧
    monotonic_invariant (trace ++ [x]) target ∧
    quota_invariant (trace ++ [x]) target maxBudget := by
  intro h_ord h_exc h_app h_mon h_quo
        h_ord_safe h_exc_safe h_app_safe h_mon_safe h_quo_safe
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · apply ordering_invariant_snoc _ _ _ _ h_ord
    exact check_ordering_safe_correct _ _ _ _ h_ord_safe
  · apply exclusive_access_invariant_snoc _ _ _ h_exc
    exact check_exclusive_access_safe_correct _ _ _ h_exc_safe
  · apply approval_invariant_snoc _ _ _ _ h_app
    exact check_approval_safe_correct _ _ _ _ h_app_safe
  · apply monotonic_invariant_snoc _ _ _ h_mon
    exact check_monotonic_safe_correct _ _ _ h_mon_safe
  · apply quota_invariant_snoc _ _ _ _ h_quo
    exact check_quota_safe_correct _ _ _ _ h_quo_safe
