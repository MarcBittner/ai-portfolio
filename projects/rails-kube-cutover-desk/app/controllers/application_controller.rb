class ApplicationController < ActionController::Base
  rescue_from ActiveRecord::RecordNotFound do
    render plain: "not found", status: :not_found
  end

  private

  def visitor = request.headers["X-Forwarded-For"].to_s.split(",").first.presence || request.remote_ip
end
