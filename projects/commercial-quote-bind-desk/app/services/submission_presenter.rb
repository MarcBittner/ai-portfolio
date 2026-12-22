class SubmissionPresenter
  def initialize(submission)
    @submission = submission
  end

  def as_json(*)
    s = @submission
    {
      id: s.id, status: s.status, business_name: s.business_name, state: s.state, class_code: s.class_code,
      classification: s.insight, steps: s.trace,
      quotes: s.quotes.map { |q| q.as_json(only: %i[id carrier premium_cents decline_reason breakdown guidance_id expires_on]) },
      policy_number: s.policy&.number
    }
  end
end
