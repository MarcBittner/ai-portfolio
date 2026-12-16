require "test_helper"

class WaitlistTest < ActionDispatch::IntegrationTest
  include ActiveJob::TestHelper
  TS = { "Accept" => "text/vnd.turbo-stream.html" }.freeze

  setup do
    seed_school
    @explorers = Cohort.find_by!(key: "explorers")
  end

  def enroll(name = "Nora Whitfield", family = "Whitfield", age = 7)
    post "/cohorts/#{@explorers.id}/enroll", params: { student_name: name, family_name: family, age: age }, headers: TS
  end

  def enrolled(name) = Enrollment.joins(:student).find_by!(students: { name: name })

  test "GET / shows Maya Okafor's flags with Approve disabled" do
    get "/"
    assert_response :success
    assert_select "[data-t=gate] h2", /Maya Okafor/
    assert_select "[data-t=gate] .flagbox.open strong", /R1/
    assert_select "[data-t=gate] .flagbox.open strong", /R3/
    assert_select "button[disabled]", /Approve for Explorers/
  end

  test "the class is full and a seventh student gets waitlist position 1" do
    assert_equal 6, @explorers.seats_taken
    enroll
    assert_response :success
    entry = WaitlistEntry.waiting.joins(enrollment: :student).find_by!(students: { name: "Nora Whitfield" })
    assert_equal 1, entry.position
    assert_equal 6, @explorers.reload.seats_taken
    assert_match "position 1", response.body
    enroll("Omar Haddad", "Haddad", 8)
    assert_equal 2, WaitlistEntry.find_by!(enrollment: enrolled("Omar Haddad")).position
  end

  test "an age outside the band is refused and audited" do
    enroll("Too Old", "Old", 15)
    assert_response :unprocessable_entity
    assert_equal "enrolment refused", AuditEvent.order(:id).last.action
    assert_equal 0, WaitlistEntry.count
  end

  test "withdrawing a student promotes the first waitlisted family exactly once, even when called twice" do
    enroll
    enroll("Omar Haddad", "Haddad", 8)
    sofia = enrolled("Sofia Alvarez")
    first = Waitlist.withdraw!(sofia)
    again = Waitlist.withdraw!(sofia)
    assert first.withdrawn
    assert_equal "Nora Whitfield", first.promoted.student.name
    assert_not again.withdrawn
    assert_nil again.promoted
    assert_nil Waitlist.promote!(@explorers.reload)
    assert_equal "approved", enrolled("Nora Whitfield").status
    assert_equal "waitlisted", enrolled("Omar Haddad").status
    assert_equal 6, @explorers.seats_taken
    assert_equal 1, AuditEvent.where(action: "promoted from waitlist").count
    assert_equal 1, WaitlistEntry.find_by!(enrollment: enrolled("Omar Haddad")).position
  end

  test "an application with an open rule is skipped, not promoted" do
    maya = enrolled("Maya Okafor")
    maya.decide!("waitlist", "Director")
    enroll
    Waitlist.withdraw!(enrolled("Sofia Alvarez"))
    assert_equal "approved", enrolled("Nora Whitfield").status
    assert_equal "waitlisted", maya.reload.status
  end

  test "the promotion broadcasts a Turbo Stream" do
    enroll
    sofia = enrolled("Sofia Alvarez")
    assert_turbo_stream_broadcasts "cohort_#{@explorers.id}", count: 2 do
      post "/enrollments/#{sofia.id}/withdrawal", headers: TS
    end
    assert_response :success
    assert_match "turbo-stream", response.body
    assert_match "Nora Whitfield", response.body
  end

  test "the audit chain verifies after enrol, withdraw and promote" do
    enroll
    Waitlist.withdraw!(enrolled("Sofia Alvarez"))
    assert AuditEvent.intact?
    actions = AuditEvent.order(:id).last(3).map(&:action)
    assert_equal ["waitlisted", "withdrawn", "promoted from waitlist"], actions
  end

  test "the notice draft is editable and never changes who was promoted" do
    enroll
    enroll("Omar Haddad", "Haddad", 8)
    promoted = Waitlist.withdraw!(enrolled("Sofia Alvarez")).promoted
    assert_match(/Nora is next on our waitlist/, promoted.notice_body)
    assert_equal "template", promoted.notice_source

    patch "/waitlist_entries/#{promoted.id}", params: { body: "Dear Whitfield family, welcome to Explorers." }, headers: TS
    assert_response :success
    assert_equal "director", promoted.reload.notice_source

    Llm.stub :available?, true do
      Llm.stub :rewrite, "Dear Whitfield family, Nora has a seat. Warmly, the director." do
        PromotionNoticeJob.perform_now(promoted.id)
      end
    end
    assert_equal "Dear Whitfield family, welcome to Explorers.", promoted.reload.notice_body

    post "/waitlist_entries/#{promoted.id}/sent", headers: TS
    assert promoted.reload.sent?
    assert_equal "approved", enrolled("Nora Whitfield").status
    assert_equal "waitlisted", enrolled("Omar Haddad").status
    patch "/waitlist_entries/#{promoted.id}", params: { body: "late edit" }, headers: TS
    assert_response :unprocessable_entity
  end

  test "a model-worded notice is used only when names and numbers check" do
    enroll
    promoted = Waitlist.withdraw!(enrolled("Sofia Alvarez")).promoted
    Llm.stub :available?, true do
      Llm.stub :rewrite, "Call 555 now" do
        PromotionNoticeJob.perform_now(promoted.id)
      end
      assert_equal "template", promoted.reload.notice_source
      Llm.stub :rewrite, "Dear Whitfield family, Nora has a seat in Explorers." do
        PromotionNoticeJob.perform_now(promoted.id)
      end
    end
    assert_equal "model", promoted.reload.notice_source
  end

  test "the path configuration is HTML for a browser and JSON for a native client" do
    get "/configurations/ios_v1", headers: { "Accept" => "text/html" }
    assert_response :success
    assert_select "[data-t=mobile] h1", "Hotwire Native screens"
    assert_match "not a shipped app", response.body
    get "/configurations/ios_v1", headers: { "Accept" => "application/json" }
    assert_equal ".*", response.parsed_body["rules"].first["patterns"].first
  end

  test "changelog, footer line and class pages render" do
    ["/changelog", "/cohorts", "/cohorts/#{@explorers.id}"].each do |path|
      get path
      assert_response :success, path
    end
    assert_match "Independent portfolio demo built for KaiPod Learning; not affiliated with KaiPod Learning and not their product.", response.body
  end

  test "reset restores the seed" do
    enroll
    assert_equal 1, WaitlistEntry.count
    post "/reset"
    assert_redirected_to "/"
    assert_equal 0, WaitlistEntry.count
    assert_equal 1, AuditEvent.count
    assert_equal 6, Cohort.find_by!(key: "explorers").seats_taken
  end

  test "the withdrawal stream replaces the stale waitlist line once the family is promoted" do
    enroll
    assert_match "on the waitlist at position 1", response.body
    post "/enrollments/#{enrolled('Sofia Alvarez').id}/withdrawal", headers: TS
    assert_response :success
    assert_match(/target="enroll-msg"/, response.body)
    assert_match "Nora Whitfield was promoted from the waitlist", response.body
    assert_no_match(/on the waitlist at position/, response.body)
  end

  test "a disabled button gets a disabled look, not only a disabled input" do
    css = Rails.root.join("app/assets/stylesheets/app.css").read
    assert_match(/button\.primary\[disabled\]/, css)
    assert_match(/button\[disabled\]/, css)
  end
end
