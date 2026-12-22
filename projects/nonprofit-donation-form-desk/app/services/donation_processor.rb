class DonationProcessor
  Result = Struct.new(:outcome, :donation, :errors, :plan, keyword_init: true)

  def initialize(campaign:, request:, key:)
    @campaign, @request, @key = campaign, request, key.to_s
  end

  def call
    return invalid(base: "Reload the page and try again.") unless @key.match?(/\A[\w-]{16,64}\z/)
    return invalid(@request.errors.to_hash.transform_values(&:first)) unless @request.valid?

    replay || charge
  rescue ActiveRecord::RecordNotUnique
    # Two submits raced; the unique index let one through.
    replay || duplicate_plan
  end

  private

  def replay
    donation = Donation.find_by(idempotency_key: @key)
    return unless donation
    return Result.new(outcome: :key_reused) if donation.request_digest != @request.digest(@campaign)

    Result.new(outcome: donation.status == "succeeded" ? :replayed : :declined, donation:, plan: donation.recurring_plan)
  end

  def charge
    if @request.expected_total_cents && @request.expected_total_cents != @request.total_cents
      return Result.new(outcome: :total_changed, errors: { base: "The total changed. Check it and give again." })
    end

    Donation.transaction do
      supporter = Supporter.create_or_find_by!(email: @request.email) { |s| s.name = @request.name.strip }
      return duplicate_plan if @request.recurring? && active_plan(supporter)

      declined = @request.card == "declines"
      plan = create_plan(supporter) if @request.recurring? && !declined
      donation = Donation.create!(
        campaign: @campaign, supporter:, recurring_plan: plan,
        amount_cents: @request.amount_cents, total_cents: @request.total_cents,
        fee_cents: @request.total_cents - @request.amount_cents,
        status: declined ? "declined" : "succeeded",
        idempotency_key: @key, request_digest: @request.digest(@campaign)
      )
      Result.new(outcome: declined ? :declined : :succeeded, donation:, plan:)
    end
  end

  def active_plan(supporter)
    supporter.recurring_plans.active.find_by(campaign: @campaign, cadence: @request.frequency)
  end

  def create_plan(supporter)
    supporter.recurring_plans.create!(
      campaign: @campaign, cadence: @request.frequency, amount_cents: @request.amount_cents,
      cover_fee: @request.cover_fee, next_charge_on: Date.current + RecurringPlan::CADENCES.fetch(@request.frequency)
    )
  end

  def duplicate_plan
    Result.new(outcome: :already_giving,
               errors: { base: "This email already gives #{@request.frequency} to this campaign. You can change that gift from its receipt, or give once." })
  end

  def invalid(errors) = Result.new(outcome: :invalid, errors:)
end
