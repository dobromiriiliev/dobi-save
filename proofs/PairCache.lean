import Std.Tactic.BVDecide

/-!
Byte-pair rank cache in token_harness/bridge.cjs, rank(s).
Both inputs are UTF-8 bytes. JavaScript bitwise operators use 32-bit
words, with logical right shift for >>>. The model assumes the two
bytes have already been selected and a cache entry has been written.
-/
namespace PairCache

abbrev Byte := BitVec 8
abbrev Word := BitVec 32

def pairId (a b : Byte) : Word := (a.zeroExtend 32 <<< 8) ||| b.zeroExtend 32
def tag (a b : Byte) : Word := pairId a b >>> 12
def idx (a b : Byte) : Word := (pairId a b ^^^ tag a b) &&& 4095

theorem bounds (a b : Byte) : idx a b < 4096 ∧ tag a b < 16 := by
  unfold idx tag pairId
  bv_decide

theorem index_tag_injective (a b c d : Byte)
    (slot : idx a b = idx c d) (check : tag a b = tag c d) :
    a = c ∧ b = d := by
  unfold idx tag pairId at *
  bv_decide

-- Payload 1 denotes infinity. Payloads 2..262143 denote rank + 2.
-- Zero is reserved for an empty slot.
def store (a b : Byte) (payload : BitVec 18) : Word :=
  (tag a b <<< 18) ||| payload.zeroExtend 32

def probe (a b : Byte) (entry : Word) : Word :=
  if entry >>> 18 = tag a b then entry &&& 262143 else 0

theorem empty_misses (a b : Byte) : probe a b 0 = 0 := by
  unfold probe tag pairId
  bv_decide

theorem probe_same_slot (a b c d : Byte) (payload : BitVec 18)
    (slot : idx a b = idx c d) :
    probe c d (store a b payload) =
      if a = c ∧ b = d then payload.zeroExtend 32 else 0 := by
  unfold probe store idx tag pairId at *
  bv_decide

-- The admitted finite ranks must leave room for the two sentinel values.
theorem finite_rank (a b : Byte) (r : Word) (fits : r ≤ 262141) :
    let entry := (tag a b <<< 18) ||| (r + 2)
    let hit := probe a b entry
    hit ≠ 0 ∧ hit ≠ 1 ∧ hit - 2 = r ∧ entry = store a b ((r + 2).truncate 18) := by
  dsimp only
  unfold probe store tag pairId
  bv_decide

theorem infinity_rank (a b : Byte) :
    probe a b ((tag a b <<< 18) ||| 1) = 1 := by
  unfold probe tag pairId
  bv_decide

end PairCache
