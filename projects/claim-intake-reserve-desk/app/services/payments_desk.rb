class PaymentsDesk
  Refused = Class.new(StandardError)

  # The claim row lock serialises concurrent requests so the reserve cannot be overdrawn.
  def self.request(claim:, actor:, amount_cents:, payee:, request_key:)
    Claim.transaction do
      claim.lock!
      earlier = Payment.find_by(request_key:)
      if earlier
        next earlier if earlier.claim_id == claim.id && earlier.amount_cents == amount_cents

        raise Refused, "That request key was already used for a different payment"
      end
      raise Refused, "Enter an amount above zero" unless amount_cents.positive?
      raise Refused, "Enter a payee" if payee.blank?
      raise Refused, "Only #{claim.adjuster.name} or a supervisor can pay on this claim" unless actor.supervisor || actor == claim.adjuster

      available = claim.available_cents
      if amount_cents > available
        raise Refused, "#{Money.format(amount_cents)} is more than the #{Money.format(available)} left in reserve"
      end

      limit = [actor, claim.adjuster].min_by(&:authority_cents)
      within = amount_cents <= limit.authority_cents
      payment = claim.payments.create!(amount_cents:, payee:, request_key:, requested_by: actor.name,
                                       status: within ? "issued" : "pending_approval")
      claim.increment!(:paid_cents, amount_cents) if within
      claim.events.create!(message: within ? "#{actor.name} issued #{Money.format(amount_cents)} to #{payee}" :
        "#{actor.name} asked for #{Money.format(amount_cents)}, above #{limit.name}'s #{Money.format(limit.authority_cents)} limit, so a second person must approve")
      payment
    end
  end

  def self.approve(payment:, actor:)
    Claim.transaction do
      claim = payment.claim.lock!
      payment.reload
      raise Refused, "This payment is already issued" unless payment.status == "pending_approval"
      raise Refused, "You cannot approve your own request" if actor.name == payment.requested_by
      if payment.amount_cents > actor.authority_cents
        raise Refused, "#{Money.format(payment.amount_cents)} is above #{actor.name}'s authority of #{Money.format(actor.authority_cents)}"
      end

      payment.update!(status: "issued", approved_by: actor.name)
      claim.increment!(:paid_cents, payment.amount_cents)
      claim.events.create!(message: "#{actor.name} approved #{Money.format(payment.amount_cents)} to #{payment.payee}")
      payment
    end
  end
end
