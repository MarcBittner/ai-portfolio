# Loads everything the board shows in a fixed number of queries, however many claims there are.
module Board
  def self.call
    claims = Claim.includes(:policy, :adjuster, :diaries, :payments).order(:id).to_a
    reports = LossReport.order(:id).includes(:claim).to_a
    {
      reports: reports.map { |r| { id: r.id, channel: r.channel, body: r.body, status: r.status, reason: r.hold_reason, claim: r.claim&.number } },
      claims: claims.map { |c| summary(c) },
      totals: {
        waiting: reports.count { |r| r.status == "received" },
        opened: reports.count { |r| r.status == "opened" },
        held: reports.count { |r| r.status == "held" },
        reserve_cents: claims.sum(&:reserve_cents),
        paid_cents: claims.sum(&:paid_cents)
      }
    }
  end

  def self.summary(claim)
    next_diary = claim.diaries.reject(&:done).min_by(&:due_on)
    {
      id: claim.id, number: claim.number, holder: claim.policy.holder, state: claim.policy.state,
      peril: claim.peril, loss_on: claim.loss_on, adjuster: claim.adjuster.name,
      reserve_cents: claim.reserve_cents, paid_cents: claim.paid_cents, available_cents: claim.available_cents,
      needs_approval: claim.payments.any? { |p| p.status == "pending_approval" },
      next_task: next_diary&.task, next_due: next_diary&.due_on
    }
  end

  def self.detail(claim)
    policy = claim.policy
    summary(claim).merge(
      policy: policy.number, estimate_cents: claim.estimate_cents,
      deductible_cents: policy.deductible_cents, limit_cents: policy.limit_cents, adjuster_id: claim.adjuster_id,
      diaries: claim.diaries.sort_by(&:due_on).map { |d| d.slice(:id, :task, :due_on, :done) },
      payments: claim.payments.sort_by(&:id).map { |p| p.slice(:id, :amount_cents, :payee, :status, :requested_by, :approved_by) },
      events: claim.events.order(:id).pluck(:message),
      actors: Adjuster.order(:id).map { |a| a.slice(:id, :name, :authority_cents, :supervisor) }
    )
  end
end
