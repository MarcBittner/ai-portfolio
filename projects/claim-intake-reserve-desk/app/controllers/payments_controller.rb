class PaymentsController < ApplicationController
  def create
    claim = Claim.find(params[:id])
    actor = Adjuster.find(params[:actor_id])
    keeping_refusals(claim, "payment asked by #{actor.name}") do
      PaymentsDesk.request(claim:, actor:, amount_cents: amount_cents,
                           payee: params[:payee].to_s.strip.first(80), request_key: params[:request_key].to_s.presence || SecureRandom.uuid)
    end
    render json: Board.detail(claim.reload), status: :created
  end

  def approve
    payment = Payment.find(params[:id])
    actor = Adjuster.find(params[:actor_id])
    keeping_refusals(payment.claim, "approval by #{actor.name}") { PaymentsDesk.approve(payment:, actor:) }
    render json: Board.detail(payment.claim.reload)
  end

  private

  # Written outside the desk's transaction, which a refusal rolls back.
  def keeping_refusals(claim, what)
    yield
  rescue PaymentsDesk::Refused => e
    claim.events.create!(message: "Refused #{what}: #{e.message}")
    raise
  end

  def amount_cents
    text = params[:amount].to_s.delete("$, ")
    raise PaymentsDesk::Refused, "Enter the amount in dollars, for example 2500.00" unless text.match?(/\A\d{1,9}(\.\d{1,2})?\z/)

    (BigDecimal(text) * 100).to_i
  end
end
