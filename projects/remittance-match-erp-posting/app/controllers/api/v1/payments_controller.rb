module Api
  module V1
    class PaymentsController < ActionController::API
      before_action do
        @desk = Desk.find_by(token: request.headers["X-Desk-Token"].to_s)
        render json: { error: "Send the X-Desk-Token shown on the page" }, status: :unauthorized unless @desk
      end

      def index
        render json: @desk.payments.order(:id).map { _1.slice(:id, :bank_trace, :customer, :amount_cents, :status, :proposal) }
      end

      def posting
        return render json: { error: "No such payment" }, status: :not_found unless @desk.payments.exists?(params[:id])

        result = Poster.post(@desk, params[:id].to_i, key: request.headers["Idempotency-Key"].to_s.first(100), actor: "api",
                             approval: params[:approval_reason].to_s.first(120).presence)
        response.headers["Idempotent-Replayed"] = "true" if result.replayed
        render json: result.body, status: result.http_status
      end
    end
  end
end
