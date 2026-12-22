class ApplicationController < ActionController::API
  rescue_from ActiveRecord::RecordNotFound do
    render json: { error: "Not found. Press Reset sample data." }, status: :not_found
  end
  rescue_from PaymentsDesk::Refused do |e|
    render json: { error: e.message }, status: :unprocessable_content
  end
end
