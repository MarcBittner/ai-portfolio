class PaymentsController < ApplicationController
  def create
    claim = Claim.find(params[:id])
    PaymentsDesk.request(claim:, actor: Adjuster.find(params[:actor_id]), amount_cents: amount_cents,
                         payee: params[:payee].to_s.strip.first(80), request_key: params[:request_key].to_s.presence || SecureRandom.uuid)
    render json: Board.detail(claim.reload), status: :created
  end

  def approve
    payment = Payment.find(params[:id])
    PaymentsDesk.approve(payment:, actor: Adjuster.find(params[:actor_id]))
    render json: Board.detail(payment.claim.reload)
  end

  private

  def amount_cents
    text = params[:amount].to_s.delete("$, ")
    raise PaymentsDesk::Refused, "Enter the amount in dollars, for example 2500.00" unless text.match?(/\A\d{1,9}(\.\d{1,2})?\z/)

    (BigDecimal(text) * 100).to_i
  end
end
