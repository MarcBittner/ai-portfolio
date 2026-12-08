require "test_helper"

class ImporterTest < ActiveSupport::TestCase
  def run_import(key)
    sample = FeedSample.find(key)
    import = Import.create!(sample_key: key, supplier: sample.supplier, mapping_json: sample.expected.to_json,
                            mapping_sources_json: {}.to_json)
    Importer.call(import)
    import.reload
  end

  test "hotel statement: four accepted, four rejected, fully explained" do
    i = run_import("hotel")
    assert_equal [4, 4], [i.rows_ok, i.rows_rejected]
    reasons = i.import_rejects.map(&:reason)
    assert(reasons.any? { |r| r.include?("duplicate") })
    assert(reasons.any? { |r| r.include?("missing booking reference") })
    assert(reasons.any? { |r| r.include?("exceeds the sale") })
    assert(reasons.any? { |r| r.include?("impossible date") })
    assert_equal 63_905, i.accepted_total_cents
    assert_equal 123_700, i.rejected_total_cents
    assert i.balanced?
  end

  test "cruise statement: clawback is held back and the statement still reconciles" do
    i = run_import("cruise")
    assert_equal [5, 1], [i.rows_ok, i.rows_rejected]
    assert_match(/clawback/, i.import_rejects.first.reason)
    assert i.balanced?
  end

  test "tour statement: 15.00 unexplained is flagged" do
    i = run_import("tour")
    assert_equal 0, i.rows_rejected
    assert_equal 1_500, i.unexplained_cents
    refute i.balanced?
    note, source = FinanceNote.call(i)
    assert_match(/hold posting/, note)
    assert_match(/template/, source)
  end

  test "importing the same statement twice adds nothing" do
    run_import("tour")
    again = run_import("tour")
    assert_equal [0, 5], [again.rows_ok, again.rows_skipped]
    assert_equal 5, Booking.count
  end

  test "an unmapped required field rejects every line instead of crashing" do
    sample = FeedSample.find("hotel")
    mapping = sample.expected.except("start_on")
    import = Import.create!(sample_key: "hotel", supplier: sample.supplier, mapping_json: mapping.to_json, mapping_sources_json: "{}")
    Importer.call(import)
    assert_equal 8, import.reload.rows_rejected
    assert_equal 0, Booking.count
  end

  test "finance note: model numbers must match the ledger" do
    i = run_import("cruise")
    good = Gateway::Reply.new(text: "Accepted 2,364.50 USD; 1 line rejected.", tier: "fallback", label: "")
    Gateway.stub(:chat, good) { assert_match(/model/, FinanceNote.call(i).last) }
    bad = Gateway::Reply.new(text: "Accepted 9,999.00 USD.", tier: "fallback", label: "")
    Gateway.stub(:chat, bad) { assert_match(/failed the number check/, FinanceNote.call(i).last) }
  end
end
