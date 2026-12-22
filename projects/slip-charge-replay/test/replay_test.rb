require "test_helper"

class ReplayTest < ActiveSupport::TestCase
  self.use_transactional_tests = true

  def replay(key) = Replay.call(Change.find(key))

  test "today's code reproduces the ledger exactly" do
    Reservation.includes(:marina).each do |r|
      assert_equal Change::COLUMNS.index_with { |c| r[c] }, Charge.call(r.marina, nights: r.nights, length_ft: r.length_ft)
    end
  end

  test "the rounding clean-up is blocked because Florida tax moves by a cent" do
    result = replay("one_rounding_helper")
    assert_not result[:passed]
    assert_operator result[:unexpected], :>, 0
    assert_equal ["Florida"], result[:examples].map { |e| e[:region] }.uniq
    assert(result[:examples].all? { |e| e[:diff][:tax].then { |a, b| b - a == 1 } })
  end

  test "VAT keyed on country also reaches Canada" do
    result = replay("euro_vat_included")
    assert_not result[:passed]
    assert_equal ["Nova Scotia"], result[:examples].reject { |e| e[:allowed] }.map { |e| e[:region] }.uniq
  end

  test "VAT keyed on currency moves euro bookings only" do
    result = replay("euro_vat_by_currency")
    assert result[:passed]
    assert_operator result[:changed], :>, 0
    assert_equal ["EUR"], result[:examples].map { |e| e[:currency] }.uniq
  end

  test "a discount that skips the fee and payout does not balance" do
    result = replay("long_stay_discount")
    assert_not result[:passed]
    assert_equal result[:changed], result[:unbalanced]
  end

  test "the balanced discount passes" do
    result = replay("long_stay_discount_balanced")
    assert result[:passed]
    assert_equal 0, result[:unbalanced]
    assert_equal Reservation.where("nights >= 28").count, result[:changed]
  end

  test "a model note that invents a number or clears a blocked change is refused" do
    change = Change.find("one_rounding_helper")
    note = ReviewNote.new(change, replay(change.key), gateway: "")
    assert_match "did not measure", note.problem("This moves 987654 dollars.")
    assert_match "safe", note.problem("Looks good to me.")
    assert_nil note.problem("Keep the Florida rule and replay.")
    assert_equal "template", note.call[:source]
  end
end
