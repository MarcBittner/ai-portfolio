class DonationsController < ApplicationController
  STATUS = { succeeded: :created, replayed: :ok, declined: :payment_required, already_giving: :conflict,
             total_changed: :conflict, key_reused: :conflict, invalid: :unprocessable_entity }.freeze

  def new
    @campaigns = Campaign.order(:id)
    @campaign = params[:slug] ? Campaign.find_by!(slug: params[:slug]) : @campaigns.first!
  end

  def create
    campaign = Campaign.find_by!(slug: params[:slug])
    request_form = DonationRequest.new(params.permit(:name, :email, :amount_cents, :expected_total_cents, :frequency, :cover_fee, :card))
    result = DonationProcessor.new(campaign:, request: request_form, key: request.headers["Idempotency-Key"]).call

    # The money moved but the browser never hears back, which is the case the key exists for.
    if result.outcome == :succeeded && request_form.card == "drops"
      return render json: { outcome: "lost" }, status: :gateway_timeout
    end

    render json: payload(result, campaign), status: STATUS.fetch(result.outcome)
  end

  private

  def payload(result, campaign)
    body = { outcome: result.outcome, errors: result.errors || {} }
    return body unless %i[succeeded replayed].include?(result.outcome)

    body.merge(
      receipt: result.donation.receipt_number,
      total_cents: result.donation.total_cents,
      raised_cents: campaign.raised_cents,
      charges_for_key: Donation.succeeded.where(idempotency_key: result.donation.idempotency_key).count,
      manage_path: result.plan && manage_plan_path(result.plan.token)
    )
  end
end
