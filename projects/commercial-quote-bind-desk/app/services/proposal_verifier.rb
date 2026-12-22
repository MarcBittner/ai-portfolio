class ProposalVerifier
  def call(proposal, description:, passages:, source:)
    words = description.downcase.scan(/[a-z]+/) & Catalog.classes.dig(proposal[:class_code], "keywords").to_a
    insight = Insight.new(**proposal, evidence: words, source: source)
    return insight.with(status: "rejected", problems: [ "No class code we write matches this answer." ]) unless Catalog.classes.key?(insight.class_code)

    problems = problems_for(insight, passages)
    insight.with(status: problems.empty? ? "verified" : "needs_review", problems: problems)
  end

  private

  def problems_for(insight, passages)
    cited = passages.find { |p| p["id"] == insight.guidance_id }
    [
      ("Fewer than two words in the description point to this class, so an agent should confirm." if insight.evidence.size < 2),
      ("It cites a guideline that was not retrieved." unless cited),
      ("The guideline it cites is for a different class." if cited && cited["class"] != insight.class_code),
      ("The quoted guideline text is not in that guideline." if cited && !quoted?(cited, insight.guidance_quote))
    ].compact
  end

  def quoted?(passage, quote) = quote.to_s.strip.length >= 20 && passage["text"].include?(quote.to_s.strip)
end
