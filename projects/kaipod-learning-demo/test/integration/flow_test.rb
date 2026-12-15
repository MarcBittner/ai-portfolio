require "test_helper"

class FlowTest < ActionDispatch::IntegrationTest
  include ActiveJob::TestHelper
  TS = { "Accept" => "text/vnd.turbo-stream.html" }.freeze

  setup { seed_school }

  def application(name) = Enrollment.joins(:student).find_by!(students: { name: name })

  test "health and pages render" do
    get "/health"
    assert_response :success
    %w[/attendance /billing /audit /cohorts /].each do |path|
      get path
      assert_response :success, path
    end
    assert_select "turbo-frame#detail"
  end

  test "approving with open flags is refused with 422 and shown to the director" do
    post "/enrollments/#{application('Priya Raman').id}/approve"
    assert_response :unprocessable_entity
    assert_select ".error", /still open/
  end

  test "approve a clean application redirects to the queue" do
    post "/enrollments/#{application('Jonah Weiss').id}/approve"
    assert_redirected_to "/enrollments"
    assert_equal "approved", application("Jonah Weiss").status
  end

  test "waive form needs a reason" do
    post "/enrollments/#{application('Theo Lindqvist').id}/decide", params: { decision: "waive", rule: "R2", reason: "no" }
    assert_response :unprocessable_entity
  end

  test "marking attendance replies with a turbo stream and queues the note job" do
    sofia = Student.find_by!(name: "Sofia Alvarez")
    assert_enqueued_with(job: AttendanceNoteJob, args: [sofia.id]) do
      patch "/attendance/#{sofia.id}", params: { status: "present" }, headers: TS
    end
    assert_response :success
    assert_match "turbo-stream", response.body
    assert_equal "present", AttendanceRecord.find_by!(student: sofia, day: School.today).status
  end

  test "payment replay is recognised in the page" do
    fam = Family.find_by!(name: "Raman")
    2.times { post "/families/#{fam.id}/payments", params: { amount: "500", key: "pay-raman-dec" }, headers: TS }
    assert_match "Replay recognised", response.body
    assert_equal 1, LedgerEntry.where(idempotency_key: "payment:pay-raman-dec").count
  end

  test "invoice run is queued, not run inline" do
    assert_enqueued_with(job: MonthlyInvoiceJob, args: ["2026-12"]) do
      post "/billing/run", params: { month: "2026-12" }, headers: TS
    end
    assert_match "queued in Sidekiq", response.body
  end

  test "native path configuration" do
    get "/configurations/ios_v1", headers: { "Accept" => "application/json" }
    assert_response :success
    assert_equal ".*", response.parsed_body["rules"].first["patterns"].first
  end
end
