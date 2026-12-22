require "test_helper"

class IntakeTest < ActiveSupport::TestCase
  setup { SampleData.load! }

  def run_all = LossReport.order(:id).each { |r| Intake.call(r) }

  def report(policy: "HO-10231", loss_on: Date.current - 3, cause: "Kitchen fire", estimate: "$5,000")
    LossReport.create!(channel: "email", body: "Policy: #{policy}\nDate of loss: #{loss_on}\nCause: #{cause}\nEstimate: #{estimate}\n")
  end

  test "eight sample reports open claims and four are held with a reason" do
    run_all
    assert_equal 8, Claim.count
    reasons = LossReport.where(status: "held").order(:id).pluck(:hold_reason)
    assert_match "No policy HO-10321", reasons[0]
    assert_match "Possible duplicate of CLM-00001", reasons[1]
    assert_match "does not cover flood", reasons[2]
    assert_match "not in force", reasons[3]
  end

  test "reserve is the estimate less the deductible, capped at the limit" do
    assert_equal 400_000, Intake.call(report).reserve_cents
    assert_equal 25_000_000, Intake.call(report(loss_on: Date.current - 30, estimate: "900000")).reserve_cents
  end

  test "adjusters are licensed in the policy state and share the load" do
    run_all
    Claim.includes(:adjuster, :policy).each { |c| assert c.adjuster.licensed_in?(c.policy.state), c.number }
    assert_operator Claim.group(:adjuster_id).count.values.max, :<=, 4
    assert_equal 3, Claim.first.diaries.count
  end

  test "unreadable input is held, not guessed" do
    held = report(loss_on: "last Tuesday", estimate: "about five grand")
    assert_nil Intake.call(held)
    assert_match "not YYYY-MM-DD", held.hold_reason
    assert_match "not an amount", held.hold_reason
  end

  test "running intake twice on one report opens one claim" do
    r = report
    assert_equal Intake.call(r), Intake.call(r)
    assert_equal 1, Claim.count
  end

  test "the board uses the same number of queries for one claim or eight" do
    Intake.call(report)
    one = queries { Board.call }
    SampleData.load!
    run_all
    assert_equal one, queries { Board.call }
  end

  def queries
    count = 0
    ActiveSupport::Notifications.subscribed(->(*, payload) { count += 1 unless %w[SCHEMA TRANSACTION].include?(payload[:name]) }, "sql.active_record") { yield }
    count
  end
end
