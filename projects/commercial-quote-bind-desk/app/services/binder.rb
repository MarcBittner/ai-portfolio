# Binding is safe to retry: one key, one policy.
class Binder
  Refused = Class.new(StandardError)

  def call(quote, idempotency_key:)
    raise Refused, "Send an Idempotency-Key." if idempotency_key.blank?

    quote.submission.with_lock do
      replay = Policy.find_by(idempotency_key: idempotency_key)
      next replayed(replay, quote) if replay

      refuse_unless_bindable(quote)
      policy = Policy.create!(submission: quote.submission, quote: quote, idempotency_key: idempotency_key,
                              number: format("GL-%<year>d-%<n>05d", year: Date.current.year, n: quote.id))
      quote.submission.update!(status: "bound")
      [ policy, false ]
    end
  end

  private

  def replayed(policy, quote)
    raise Refused, "That key was already used for another quote." unless policy.quote_id == quote.id

    [ policy, true ]
  end

  def refuse_unless_bindable(quote)
    raise Refused, "This business already has a bound policy." if quote.submission.status == "bound"
    raise Refused, "This carrier declined, so there is nothing to bind." unless quote.offered?
    raise Refused, "This quote has expired. Ask for a new one." if quote.expired?
  end
end
