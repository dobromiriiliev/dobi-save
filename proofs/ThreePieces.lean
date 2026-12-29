/-
Scope: source/token_harness/bridge.cjs, size(word), n === 3.
The three current pieces may already contain several encoded bytes.
Assume they partition the encoded word, both scores equal the corresponding
pair ranks, and the whole word has no rank. A fixed rank function returns
none for Infinity and some n for any finite rank (including zero).
This checks the count shortcut against finishing greedy merges. It does
not verify encoding, lookup, cache correctness, or earlier array updates.
Run with Lean 4.37.1 using lean ThreePieces.lean.
-/
namespace ThreePieces

abbrev Piece := List UInt8
abbrev Rank := Piece → Option Nat

/-- With two pieces only one possible adjacent pair remains. -/
def finishTwo (rank : Rank) (x y : Piece) : List Piece :=
  match rank (x ++ y) with
  | none => [x, y]
  | some _ => [x ++ y]

/-- Full greedy tail, retaining the first minimum on ties. -/
def greedy (rank : Rank) (a b c : Piece) : List Piece :=
  match rank (a ++ b), rank (b ++ c) with
  | none, none => [a, b, c]
  | some _, none => finishTwo rank (a ++ b) c
  | none, some _ => finishTwo rank a (b ++ c)
  | some l, some r =>
    if r < l then finishTwo rank a (b ++ c) else finishTwo rank (a ++ b) c

def shortcut (left right : Option Nat) : Nat :=
  if left.isSome || right.isSome then 2 else 3

-- Direct induction keeps both proofs free even of propositional extensionality.
private theorem assoc (x y z : Piece) : x ++ y ++ z = x ++ (y ++ z) := by
  induction x with
  | nil => rfl
  | cons u _ ih => exact congrArg (List.cons u) ih

theorem three_correct (rank : Rank) (a b c : Piece)
    (absent : rank (a ++ b ++ c) = none) :
    (greedy rank a b c).flatten = [a, b, c].flatten ∧
    (greedy rank a b c).length = shortcut (rank (a ++ b)) (rank (b ++ c)) := by
  have left : finishTwo rank (a ++ b) c = [a ++ b, c] := by
    unfold finishTwo
    rw [absent]
  have right : finishTwo rank a (b ++ c) = [a, b ++ c] := by
    unfold finishTwo
    rw [← assoc, absent]
  have lj : [a ++ b, c].flatten = [a, b, c].flatten := assoc a b (c ++ [])
  have rj : [a, b ++ c].flatten = [a, b, c].flatten :=
    congrArg (fun x => a ++ x) (assoc b c [])
  unfold greedy
  cases rank (a ++ b) with
  | none =>
    cases rank (b ++ c) with
    | none => exact ⟨rfl, rfl⟩
    | some _ => rw [right]; exact ⟨rj, rfl⟩
  | some l =>
    cases rank (b ++ c) with
    | none => rw [left]; exact ⟨lj, rfl⟩
    | some r =>
      dsimp only
      split
      · rw [right]; exact ⟨rj, rfl⟩
      · rw [left]; exact ⟨lj, rfl⟩

theorem any_finite (rank : Rank) (a b c : Piece)
    (absent : rank (a ++ b ++ c) = none)
    (finite : rank (a ++ b) ≠ none ∨ rank (b ++ c) ≠ none) :
    (greedy rank a b c).length = 2 := by
  rw [(three_correct rank a b c absent).2]
  revert finite
  cases rank (a ++ b) <;> cases rank (b ++ c) <;> intro h
  · exact False.elim (h.elim (fun k => k rfl) (fun k => k rfl))
  all_goals rfl

#print axioms three_correct
#print axioms any_finite
end ThreePieces
