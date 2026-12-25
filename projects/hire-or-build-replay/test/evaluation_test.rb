require "test_helper"

# Every expected number here was worked out on paper from the rows in the test.
class EvaluationTest < ActiveSupport::TestCase
  include Hand

  # 4 weeks; each has 10 clean refunds of 12 min (2 h) and 6 domain cases of 30 min (3 h): 5 h a week.
  def month(extra = [])
    (1..4).flat_map { |w| Array.new(10) { refund(week: w) } + Array.new(6) { other(week: w) } } + extra
  end

  test "hours, capacity and gap come from the log" do
    got = evaluate(month, people: 1, case_hours: 4)
    assert_in_delta 5.0, got[:workload][:hours]
    assert_in_delta 1.0, got[:workload][:gap]
    assert_equal ["Domain setup", "Refund request"], got[:workload][:rows].map { _1["kind"] }
    assert_in_delta 0.6, got[:workload][:rows][0]["share"]
  end

  test "the last quarter of the weeks stays closed until it is opened" do
    got = evaluate(month([refund(week: 4, dispute_open: true, outcome: "decline")]), stops: [])
    assert_equal [1, 2, 3], got[:weeks][:tuning]
    assert_equal [4], got[:weeks][:aside]
    assert_nil got[:aside]
    assert_equal 0, got[:tuning][:different]
  end

  test "a difference costs its fixing time when alone, and only the look when a person approves" do
    rows = month([refund(week: 1, dispute_open: true, outcome: "decline")])
    got = evaluate(rows, stops: [], fix_minutes: 30, approve_minutes: 2)
    # Weeks 1-3: 30 right x 12 = 360 min. Alone: 360 - 30 = 330 min = 5.5 h over 3 weeks.
    # Approved: 360 - 31 x 2 = 298 min over 3 weeks.
    assert_equal 1, got[:tuning][:different]
    assert_in_delta 5.5 / 3, got[:tuning][:alone_hours], 0.001
    assert_in_delta 298 / 180.0, got[:tuning][:approved_hours], 0.001
  end

  test "a stop is judged by what it catches and what it costs" do
    rows = month([refund(week: 1, dispute_open: true, outcome: "decline"), refund(week: 2, dispute_open: true)])
    stop = evaluate(rows, stops: [])[:stops].find { _1[:key] == "dispute" }
    assert_equal 2, stop[:touches]
    assert_equal 1, stop[:catches]
  end

  test "before the kept weeks are opened there is no decision" do
    assert_equal "not_yet", evaluate(month, people: 1, case_hours: 4)[:verdict][:kind]
  end

  test "opened and clean, but too few cases: a person still approves" do
    got = evaluate(month, people: 1, case_hours: 4, growth: 0, opened: true)
    # 10 cases without a difference: the true rate may still be 1 - 0.05^(1/10) = 25.9 %.
    assert_in_delta 0.2589, got[:aside][:worst_rate], 0.0001
    assert_equal "approved", got[:verdict][:mode]
    # Saved 10 x (12 - 2) min = 1.667 h a week against 1 h short.
    assert_equal "build", got[:verdict][:kind]
    assert_in_delta(-0.6667, got[:verdict][:gap_after], 0.001)
  end

  test "a rule known to be wrong too often is not shipped, not even with approval" do
    rows = month([refund(week: 1, dispute_open: true, outcome: "decline")])
    # 1 of 41 cases is 2.4 %, above the 2 % that is accepted and below 3 %.
    options = { people: 1, case_hours: 4, stops: [], opened: true }
    assert_equal "not_yet", evaluate(rows, **options)[:verdict][:kind]
    assert_equal "build", evaluate(rows, **options, tolerance: 3)[:verdict][:kind]
    assert_equal "build", evaluate(rows, **options, stops: ["dispute"])[:verdict][:kind]
  end

  test "enough clean cases let the tool act alone" do
    got = evaluate(month, people: 1, case_hours: 4, tolerance: 30, opened: true)
    assert_equal "alone", got[:verdict][:mode]
    assert_in_delta 2.0, got[:verdict][:saved]
  end

  test "the limit on the true rate is given for a clean test only" do
    options = { people: 1, case_hours: 4, tolerance: 30 }
    fresh = evaluate(month, **options, opened: true)
    assert_nil fresh[:tuning][:worst_rate]
    assert_in_delta 0.2589, fresh[:aside][:worst_rate], 0.0001
    assert_nil evaluate(month, **options, opened: "dispute~500")[:aside][:worst_rate]
  end

  test "changing a rule after looking uses the kept weeks up" do
    before = evaluate(month, people: 1, case_hours: 4, tolerance: 30, stops: [], opened: true)
    seen = before[:signature]
    after = WorkItem.with_log(month) do
      Evaluation.new(Ask.find("support"), settings(people: 1, case_hours: 4, tolerance: 30, stops: ["dispute"]), opened: seen).to_h
    end
    assert after[:spent]
    assert_equal "approved", after[:verdict][:mode]
    # 30 % needs ln 0.05 / ln 0.7 = 8.4, so 9 clean cases; at 10 a week that is one week.
    assert_equal 9, after[:verdict][:fresh_cases]
    assert_equal 1, after[:verdict][:fresh_weeks]
  end

  test "a gap no version of the tool can close is a hire, whatever the replay says" do
    got = evaluate(month, people: 1, case_hours: 2)
    # 3 h short; the tool can give back 2 h at most.
    assert_equal "hire_and_build", got[:verdict][:kind]
  end

  test "a hire without the tool when building costs more than the hours are worth" do
    got = evaluate(month, people: 1, case_hours: 2, hire_cost: 20_000, build_days: 200)
    assert_equal "hire", got[:verdict][:kind]
  end

  test "a tool dearer than the person loses even when it closes the gap" do
    got = evaluate(month, people: 1, case_hours: 4, hire_cost: 20_000, build_days: 100, upkeep_hours: 0, opened: true)
    # 100 days x 8 h x $90 = $72,000 against $20,000.
    assert_equal 72_000, got[:verdict][:tool_cost]
    assert_equal "hire", got[:verdict][:kind]
  end

  test "no gap, no hire and no tool" do
    assert_equal "no_gap", evaluate(month, people: 2, case_hours: 4)[:verdict][:kind]
  end

  test "approval does not close the gap but acting alone would: cover it for a while" do
    got = evaluate(month, people: 1, case_hours: 4, approve_minutes: 8, growth: 0, opened: true)
    # Approved: 10 x (12 - 8) = 40 min, 0.33 h short. Alone: 2 h saved, enough.
    assert_equal "bridge", got[:verdict][:kind]
    assert_in_delta 0.3333, got[:verdict][:gap_after], 0.001
    # 149 clean cases at 10 a week.
    assert_equal 15, got[:verdict][:fresh_weeks]
  end

  test "growth brings the gap back" do
    got = evaluate(month, people: 1, case_hours: 4, tolerance: 30, growth: 10, opened: true)
    # 3 h left against 4 h: ln(4/3) / ln 1.1 = 3.02 months.
    assert_in_delta 3.018, got[:verdict][:months], 0.001
  end

  test "a rule that hands everything over saves nothing" do
    got = evaluate(month, people: 1, case_hours: 4, limit: 1)
    assert_equal 0, got[:tuning][:acted]
    assert_equal "hire", got[:verdict][:kind]
  end

  test "the sample: four plain stops still miss something in the kept weeks" do
    ask = Ask.find("support")
    raw = Evaluation.new(ask, Settings.parse(ask, {}), opened: nil).to_h
    assert_equal "not_yet", raw[:verdict][:kind]
    assert_equal [871, 94], raw[:tuning].values_at(:acted, :different)
    assert_in_delta 11.2, raw[:workload][:gap], 0.05

    stops = %w[dispute repeat used more late]
    fixed = Evaluation.new(ask, Settings.parse(ask, { "stops" => stops }), opened: true).to_h
    assert_equal 0, fixed[:tuning][:different]
    assert_equal 156, raw[:tuning][:acted] - fixed[:tuning][:acted]
    assert_equal 3, fixed[:aside][:different]
    assert_equal ["changed"], fixed[:aside][:examples].map { _1[:caught_by] }.uniq
    assert_equal "approved", fixed[:verdict][:mode]
    assert_equal "build", fixed[:verdict][:kind]
  end

  test "the sample: ad operations needs the person" do
    ask = Ask.find("adops")
    got = Evaluation.new(ask, Settings.parse(ask, {}), opened: nil).to_h
    assert_equal "hire_and_build", got[:verdict][:kind]
    assert_in_delta 14.6, got[:workload][:gap], 0.05
    assert_in_delta 3.9, got[:tuning][:possible_hours], 0.05
    # The best case still leaves out the cases the rule gets wrong, so the reason must not claim otherwise.
    assert_match "counting only the cases it gets right", got[:verdict][:reasons].first
  end
end
