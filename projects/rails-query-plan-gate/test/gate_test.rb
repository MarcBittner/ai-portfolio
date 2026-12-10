require "minitest/autorun"
require_relative "../lib/database"
require_relative "../lib/gate"
require_relative "../lib/reviewer"

Database.boot!

class GateTest < Minitest::Test
  def change(id) = Changes.find(id)

  def test_each_bad_change_trips_its_rule_and_the_good_one_passes
    Changes::ALL.each do |c|
      r = Gate.run(c, :head)
      if c.expect
        refute r[:passed], c.id
        assert_includes Gate.failed_keys(r), c.expect, c.id
      else
        assert r[:passed], c.id
      end
    end
  end

  def test_each_fix_passes_with_the_same_answer
    Changes::ALL.select(&:fix).each do |c|
      fixed = Gate.run(c, :fix)
      assert fixed[:passed], "#{c.id}: #{Gate.failed_keys(fixed)}"
      assert_equal Gate.run(c, :head)[:result], fixed[:result], c.id
    end
  end

  def test_base_code_is_within_budget
    Changes::ALL.each { |c| assert Gate.measure(c.base, nil)[:passed], c.id }
  end

  def test_n_plus_one_is_counted
    r = Gate.run(change("last-service"), :head)
    assert_equal 51, r[:checks].find { |c| c[:key] == "queries" }[:value]
    assert_equal 50, r[:repeated]
  end

  def test_failure_comment_carries_the_plan
    r = Gate.run(change("fuel-vendor"), :head)
    assert_includes Gate.comment(change("fuel-vendor"), r), "Seq Scan on fuel_entries"
  end

  def test_migration_is_rolled_back
    Gate.run(change("fuel-vendor"), :fix)
    refute ActiveRecord::Base.connection.index_name_exists?("fuel_entries", "index_fuel_entries_on_vendor_and_fueled_at")
    refute Gate.run(change("fuel-vendor"), :head)[:passed]
  end

  def test_model_text_with_an_invented_number_is_rejected
    assert_match(/number/, Reviewer.problem("This runs 900 queries.", "queries: 51, budget 5"))
    assert_nil Reviewer.problem("This runs 51 queries; the budget is 5.", "queries: 51, budget 5")
  end

  def test_model_text_that_approves_a_failing_change_is_rejected
    assert Reviewer.problem("Looks good to me.", "")
  end

  def test_review_falls_back_without_a_model
    old = ENV.delete("LLM_GATEWAY_URL")
    c = change("daily-cost")
    assert_equal "template", Reviewer.review(c, Gate.run(c, :head))[:source]
  ensure
    ENV["LLM_GATEWAY_URL"] = old if old
  end

  def test_eval_is_green
    assert Gate.evaluate[:ok]
  end
end
