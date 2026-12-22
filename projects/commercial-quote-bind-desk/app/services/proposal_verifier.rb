class ProposalVerifier
  def call(proposal, description:, passages:, source:)
    insight = Insight.new(**proposal, source: source)
    return insight.with(status: "rejected", problems: [ "No class code we write matches this answer." ]) unless Catalog.classes.key?(insight.class_code)

    problems = problems_for(insight, description, passages)
    insight.with(status: problems.empty? ? "verified" : "needs_review", problems: problems)
  end

  private

  def problems_for(insight, description, passages)
    cited = passages.find { |p| p["id"] == insight.guidance_id }
    words = description.downcase.scan(/[a-z]+/)
    [
      ("No words from the description support it." if insight.evidence.empty?),
      ("It quotes words the description does not contain." unless insight.evidence.all? { |w| words.include?(w.downcase) }),
      ("It cites a guideline that was not retrieved." unless cited),
      ("The guideline it cites is for a different class." if cited && cited["class"] != insight.class_code),
      ("The quoted guideline text is not in that guideline." if cited && !quoted?(cited, insight.guidance_quote)),
      ("Only one word supports it, so an agent should confirm." if insight.evidence.uniq.size == 1)
    ].compact
  end

  def quoted?(passage, quote) = quote.to_s.strip.length >= 20 && passage["text"].include?(quote.to_s.strip)
end
