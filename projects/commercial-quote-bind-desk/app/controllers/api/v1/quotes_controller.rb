module Api
  module V1
    class QuotesController < BaseController
      def bind
        policy, replayed = Binder.new.call(Quote.find(params[:id]), idempotency_key: request.headers["Idempotency-Key"])
        render json: { policy_number: policy.number, quote_id: policy.quote_id, replayed: replayed }, status: replayed ? :ok : :created
      end
    end
  end
end
