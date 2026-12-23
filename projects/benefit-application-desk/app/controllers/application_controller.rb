class ApplicationController < ActionController::API
  include ActionController::Cookies

  # A JSON content type forces a preflight on cross-site requests, which the app never grants.
  before_action { head :unsupported_media_type unless request.get? || request.head? || request.media_type == "application/json" }

  rescue_from Application::NotAllowed do |error|
    render json: { error: error.message }, status: :unprocessable_content
  end
  rescue_from ActiveRecord::StaleObjectError do
    render json: { error: "This application changed in another window. Reload to see the latest answers." }, status: :conflict
  end
  rescue_from ActiveRecord::RecordNotFound do
    render json: { error: "Not found." }, status: :not_found
  end

  private

  def role = session[:role] || "applicant"
  def officer? = role == "officer"

  def require_officer
    render json: { error: "Only an officer can do that." }, status: :forbidden unless officer?
  end

  def require_applicant
    render json: { error: "Only the applicant can do that." }, status: :forbidden if officer?
  end
end
