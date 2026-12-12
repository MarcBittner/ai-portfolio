require "test_helper"

class PolicyTest < ActiveSupport::TestCase
  setup { seed_school }

  def app(name) = Enrollment.joins(:student).find_by!(students: { name: name })

  test "full cohort and missing records are flagged on the applicant" do
    assert_equal %w[R1 R3], Policy.triggered(app("Maya Okafor"))
  end

  test "age band is checked on the first day of term" do
    assert_equal %w[R2], Policy.triggered(app("Theo Lindqvist"))
  end

  test "unpaid balance of a sibling flags the new application" do
    assert_equal %w[R3 R4], Policy.triggered(app("Priya Raman"))
  end

  test "a clean application has no flags" do
    assert_empty Policy.flags(app("Jonah Weiss"))
  end

  test "a waiver closes a waivable flag but never R1" do
    theo = app("Theo Lindqvist")
    theo.decide!("waive", "Director", rule: "R2", reason: "Reads at a nine-year-old level, family agrees")
    assert_empty theo.reload.open_flags
    maya = app("Maya Okafor")
    err = assert_raises(Enrollment::Refused) { maya.decide!("waive", "Director", rule: "R1", reason: "Please make an exception") }
    assert_match "cannot be waived", err.message
  end

  test "a waiver needs a real reason" do
    err = assert_raises(Enrollment::Refused) { app("Theo Lindqvist").decide!("waive", "Director", rule: "R2", reason: "ok") }
    assert_match "12 characters", err.message
  end
end
