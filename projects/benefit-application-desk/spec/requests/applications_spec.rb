RSpec.describe "Applications API", type: :request do
  def sign_in(role) = post("/api/session", params: { role: role }, as: :json)
  def body = response.parsed_body

  def save(id, step, answers, version)
    patch "/api/applications/#{id}", params: { step: step, answers: answers, lock_version: version }, as: :json
  end

  def start
    post "/api/applications", as: :json
    body
  end

  def complete
    app = start
    save app["id"], "about", { full_name: "Sam Sample", date_of_birth: "1990-01-01", email: "sam@example.com" }, 0
    save app["id"], "residence", { basis: "general", resident_since: "2015-01-01", long_trip: "no" }, body["lock_version"]
    save app["id"], "documents", { documents: %w[green_card tax_transcripts] }, body["lock_version"]
    app["id"]
  end

  it "saves a step, keeps the answers and reports what is wrong" do
    id = start["id"]
    save id, "about", { full_name: "Sam Sample", date_of_birth: "", email: "nope" }, 0
    expect(body["step_errors"].map { |e| e["field"] }).to eq(%w[date_of_birth email])
    expect(body.dig("answers", "full_name")).to eq("Sam Sample")
  end

  it "refuses a save from a stale window" do
    id = start["id"]
    save id, "about", { full_name: "First" }, 0
    save id, "about", { full_name: "Second" }, 0
    expect(response).to have_http_status(:conflict)
  end

  it "files once however often submit is pressed" do
    id = complete
    2.times { post "/api/applications/#{id}/submit", as: :json }
    expect(body["status"]).to eq("submitted")
    expect(AuditEvent.where(application_id: id, action: "submitted").count).to eq(1)
  end

  it "does not file an incomplete application" do
    id = start["id"]
    post "/api/applications/#{id}/submit", as: :json
    expect(response).to have_http_status(:unprocessable_content)
  end

  it "keeps one visitor out of another's application and keeps drafts from officers" do
    id = start["id"]
    other = open_session
    other.get "/api/applications/#{id}"
    expect(other.response).to have_http_status(:not_found)
    sign_in "officer"
    get "/api/applications/#{id}"
    expect(response).to have_http_status(:not_found)
  end

  it "lets only an officer approve" do
    id = complete
    post "/api/applications/#{id}/submit", as: :json
    post "/api/applications/#{id}/approve", as: :json
    expect(response).to have_http_status(:forbidden)
    sign_in "officer"
    post "/api/applications/#{id}/approve", as: :json
    expect(body["status"]).to eq("approved")
  end

  it "runs an evidence request from officer to applicant and back" do
    id = complete
    post "/api/applications/#{id}/submit", as: :json
    sign_in "officer"
    post "/api/applications/#{id}/request_evidence", params: { document: "green_card", note: "Send the back side." }, as: :json
    post "/api/applications/#{id}/approve", as: :json
    expect(response).to have_http_status(:unprocessable_content)
    sign_in "applicant"
    post "/api/applications/#{id}/provide_evidence", as: :json
    expect(body["status"]).to eq("submitted")
    expect(body["history"].map { |h| h["action"] }).to include("requested evidence", "answered evidence request")
  end

  it "rejects a form post, so another site cannot act for the visitor" do
    post "/api/applications", params: { a: 1 }
    expect(response).to have_http_status(:unsupported_media_type)
  end
end
