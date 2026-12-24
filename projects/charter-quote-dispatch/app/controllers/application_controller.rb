class ApplicationController < ActionController::API
  include ActionController::Cookies

  MAX_WORKSPACES = 150

  before_action :require_json, if: -> { request.post? }
  before_action { response.headers["Cache-Control"] = "private, no-store" }

  private

  # A JSON body cannot be sent cross-site without a preflight, which this app never grants.
  def require_json
    head :unsupported_media_type unless request.media_type == "application/json"
  end

  def workspace
    @workspace ||= Workspace.find_by(token: cookies.signed[:desk]) || start_workspace
  end

  def start_workspace
    token = SecureRandom.hex(16)
    cookies.signed[:desk] = { value: token, httponly: true, same_site: :lax, expires: 1.day }
    stale = Workspace.order(updated_at: :desc).offset(MAX_WORKSPACES - 1)
    Workspace.where(id: stale.map(&:id)).delete_all
    SampleFleet.create!(token)
  end
end
