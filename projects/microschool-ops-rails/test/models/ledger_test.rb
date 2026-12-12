require "test_helper"

class LedgerTest < ActiveSupport::TestCase
  setup { seed_school }

  test "replaying a payment key credits once" do
    fam = Family.find_by!(name: "Raman")
    before = fam.balance_cents
    _, dup1 = LedgerEntry.post!(family: fam, kind: "payment", amount_cents: -50_000, memo: "p", key: "payment:abc123")
    _, dup2 = LedgerEntry.post!(family: fam, kind: "payment", amount_cents: -50_000, memo: "p", key: "payment:abc123")
    assert_not dup1
    assert dup2
    assert_equal before - 50_000, fam.balance_cents
  end

  test "reusing a key for a different amount is refused" do
    fam = Family.find_by!(name: "Raman")
    LedgerEntry.post!(family: fam, kind: "payment", amount_cents: -50_000, memo: "p", key: "payment:abc123")
    assert_raises(LedgerEntry::KeyReused) { LedgerEntry.post!(family: fam, kind: "payment", amount_cents: -10_000, memo: "p", key: "payment:abc123") }
  end
end
