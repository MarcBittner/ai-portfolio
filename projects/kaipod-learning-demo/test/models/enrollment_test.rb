require "test_helper"

class EnrollmentTest < ActiveSupport::TestCase
  setup { seed_school }

  def app(name) = Enrollment.joins(:student).find_by!(students: { name: name })

  test "sign-off is refused while a flag is open and the refusal is audited" do
    priya = app("Priya Raman")
    assert_raises(Enrollment::Refused) { priya.approve!("Director") }
    assert_equal "sign-off refused", AuditEvent.order(:id).last.action
    assert_equal "in review", priya.reload.status
  end

  test "clean application is approved and takes a seat" do
    jonah = app("Jonah Weiss")
    before = jonah.cohort.seats_taken
    jonah.approve!("Director")
    assert_equal "approved", jonah.reload.status
    assert_equal before + 1, jonah.cohort.seats_taken
  end

  test "waitlisting resolves a full cohort" do
    maya = app("Maya Okafor")
    maya.decide!("waitlist", "Director")
    assert_equal "waitlisted", maya.reload.status
  end

  test "decided applications cannot be decided again" do
    jonah = app("Jonah Weiss")
    jonah.approve!("Director")
    assert_raises(Enrollment::Refused) { jonah.decide!("decline", "Director") }
  end

  test "audit chain is intact and detects edits" do
    app("Jonah Weiss").approve!("Director")
    assert AuditEvent.intact?
    AuditEvent.order(:id).first.update_columns(detail: "tampered")
    assert_not AuditEvent.intact?
  end
end
