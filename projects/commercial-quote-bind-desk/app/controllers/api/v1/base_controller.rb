module Api
  module V1
    class BaseController < ActionController::API
      rescue_from ActiveRecord::RecordNotFound do
        render_error :not_found, "Not found."
      end
      rescue_from ActionController::ParameterMissing, QuoteWorkflow::Invalid do |e|
        render_error :unprocessable_content, e.message
      end
      rescue_from QuoteWorkflow::Conflict, Binder::Refused do |e|
        render_error :conflict, e.message
      end

      private

      def render_error(status, *messages) = render(json: { errors: messages }, status: status)
    end
  end
end
