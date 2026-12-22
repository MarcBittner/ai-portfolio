# One loss report in, one reserved and assigned claim out, or held with the reason a person needs.
class Intake
  Held = Class.new(StandardError)

  DIARIES = [["Acknowledge to policyholder", 2], ["First contact and inspection", 5], ["Review reserve", 30]].freeze

  def self.call(report, today: Date.current) = new(report, today).call

  def initialize(report, today)
    @report = report
    @today = today
  end

  def call
    LossReport.transaction do
      @report.lock!
      next @report.claim if @report.claim

      claim = open_claim
      @report.update!(status: "opened", hold_reason: nil, claim:)
      claim
    end
  rescue Held => e
    @report.update!(status: "held", hold_reason: e.message)
    nil
  end

  private

  def open_claim
    read = LossReportReader.call(@report.body)
    raise Held, read.problems.join("; ").upcase_first if read.problems.any?

    number, loss_on, peril, estimate = read.fields.values_at(:policy_number, :loss_on, :peril, :estimate_cents)
    policy = Policy.find_by(number:) or raise Held, "No policy #{number} on file"
    check_coverage(policy, loss_on, peril, estimate)

    claim = Claim.create!(policy:, peril:, loss_on:, estimate_cents: estimate, adjuster: assign(policy.state),
                          reserve_cents: [estimate - policy.deductible_cents, policy.limit_cents].min)
    claim.update!(number: format("CLM-%05d", claim.id))
    DIARIES.each { |task, days| claim.diaries.create!(task:, due_on: @today + days) }
    claim.events.create!(message: "Opened from #{@report.channel}: coverage in force, #{peril} covered")
    claim.events.create!(message: "Reserve set to #{Money.format(claim.reserve_cents)} and assigned to #{claim.adjuster.name}")
    claim
  end

  def check_coverage(policy, loss_on, peril, estimate)
    raise Held, "Loss date #{loss_on} is in the future" if loss_on > @today
    unless policy.in_force_on?(loss_on)
      raise Held, "Policy was not in force on #{loss_on} (term #{policy.effective_on} to #{policy.expires_on})"
    end
    raise Held, "Policy #{policy.number} does not cover #{peril}" unless policy.covers?(peril)

    twin = policy.claims.where(peril:, loss_on: (loss_on - 1)..(loss_on + 1)).first
    raise Held, "Possible duplicate of #{twin.number} (same policy and cause, loss date #{twin.loss_on})" if twin
    return if estimate > policy.deductible_cents

    raise Held, "Estimate #{Money.format(estimate)} is within the #{Money.format(policy.deductible_cents)} deductible"
  end

  def assign(state)
    open = Claim.group(:adjuster_id).count
    Adjuster.where(supervisor: false).order(:id).select { |a| a.licensed_in?(state) }.min_by { |a| open.fetch(a.id, 0) } or
      raise Held, "No adjuster is licensed in #{state}"
  end
end
