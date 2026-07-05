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
  have h_or : (x.actionType != target) = true ∨ prereqs.all (fun p => trace.any (fun a => a.actionType == p)) = true := Bool.or_eq_true.mp h
  rcases h_or with h_neq | h_all
  · left
    intro h_eq
    rw [h_eq] at h_neq
    have : (target != target) = false := by simp
    rw [this] at h_neq
    contradiction
  · right
    intro p hp
    have h_any := List.all_eq_true.mp h_all p hp
    rcases List.any_eq_true.mp h_any with ⟨a, ha_mem, ha_eq⟩
    use a, ha_mem
    exact eq_of_beq ha_eq
