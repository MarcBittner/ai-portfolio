# The agent's steps: retrieve guidance, propose a class, check the proposal, then price. Web and API both use it.
class QuoteWorkflow
  Conflict = Class.new(StandardError)
  Invalid = Class.new(StandardError)

  def initialize(classifier: default_classifier, search: GuidanceSearch.new, verifier: ProposalVerifier.new)
    @classifier = classifier
    @search = search
    @verifier = verifier
  end

  def submit(submission, simulate_bad_answer: false)
    submission.status = "needs_review"
    return submission unless submission.valid?

    passages = @search.call(submission.description)
    trace = [ step("Retrieve", passages.empty? ? "No guideline matched." : "Read guidelines #{passages.map { |p| p['id'] }.join(', ')}.") ]
    proposal, source = propose(submission.description, passages, trace)
    proposal, source = bad_answer(proposal) if simulate_bad_answer
    trace << step("Propose", "The #{source} suggested #{proposal[:class_code].inspect}.")
    insight = @verifier.call(proposal, description: submission.description, passages: passages, source: source)
    trace << step("Check", insight.verified? ? "Every check passed." : insight.problems.join(" "))
    submission.assign_attributes(insight: insight.to_h, trace: trace)
    submission.class_code = insight.class_code if insight.verified?
    submission.save!
    insight.verified? ? price(submission) : submission
  end

  # A person's decision outranks the model and is recorded as such.
  def confirm_class(submission, class_code)
    submission.with_lock do
      raise Conflict, "A bound policy cannot be reclassified." if submission.status == "bound"
      raise Invalid, "Unknown class code." unless Catalog.classes.key?(class_code)

      submission.class_code = class_code
      submission.trace += [ step("Agent", "Confirmed the class as #{Catalog.label(class_code)}.") ]
      price(submission)
    end
  end

  private

  def default_classifier
    url = ENV["LLM_GATEWAY_URL"]
    url.present? ? ModelClassifier.new(url: url) : KeywordClassifier.new
  end

  def propose(description, passages, trace)
    [ @classifier.call(description, passages), @classifier.source ]
  rescue ModelClassifier::Unavailable => e
    trace << step("Fallback", "The model did not answer (#{e.message}).")
    fallback = KeywordClassifier.new
    [ fallback.call(description, passages), fallback.source ]
  end

  def bad_answer(proposal)
    [ proposal.merge(guidance_id: "HM-9.9", guidance_quote: "All contractors are pre-approved with no inspection."), "simulated faulty model" ]
  end

  def price(submission)
    submission.quotes.destroy_all
    Catalog.carriers.each do |carrier|
      result = Rating.new(carrier).call(submission)
      submission.quotes.create!(
        carrier: carrier["name"], premium_cents: result.premium_cents, breakdown: result.breakdown,
        decline_reason: result.decline_reason, expires_on: (Date.current + Quote::VALID_DAYS if result.premium_cents),
        guidance_id: Catalog.guidance.find { |g| g["carrier"] == carrier["name"] && g["class"] == submission.class_code }&.fetch("id")
      )
    end
    submission.quotes.reload
    submission.status = submission.offered.any? ? "quoted" : "declined"
    submission.trace += [ step("Price", "#{submission.offered.size} of #{submission.quotes.size} carriers offered a quote.") ]
    submission.save!
    submission
  end

  def step(name, detail) = { "name" => name, "detail" => detail }
end
