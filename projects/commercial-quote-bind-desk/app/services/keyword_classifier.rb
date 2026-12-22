class KeywordClassifier
  def source = "built-in reader"

  def call(description, passages)
    words = description.downcase.scan(/[a-z]+/)
    code, hits = Catalog.classes.map { |key, c| [ key, words & c["keywords"] ] }.max_by { |_, h| h.size }
    code = nil if hits.empty?
    passage = passages.find { |p| p["class"] == code }
    { class_code: code, evidence: hits, guidance_id: passage&.fetch("id"), guidance_quote: passage&.fetch("text") }
  end
end
