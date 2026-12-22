# Lexical retrieval: cosine similarity over TF-IDF vectors, held in memory.
class GuidanceSearch
  STOPWORDS = %w[a an and are as at be for from in is of on or the to up we when with].to_set

  def initialize(passages = Catalog.guidance)
    @passages = passages
    docs = passages.map { |p| tokens(p["text"]) }
    frequency = docs.flat_map(&:uniq).tally
    @idf = frequency.transform_values { |n| Math.log((docs.size + 1.0) / n) }
    @vectors = docs.map { |d| vector(d) }
  end

  def call(text, limit: 4)
    query = vector(tokens(text))
    @passages.zip(@vectors)
             .map { |passage, v| [ passage, cosine(query, v) ] }
             .select { |_, score| score.positive? }
             .sort_by { |_, score| -score }
             .first(limit)
             .map { |passage, score| passage.merge("score" => score.round(3)) }
  end

  private

  def tokens(text) = text.downcase.scan(/[a-z]+/).reject { |w| STOPWORDS.include?(w) }.map { |w| stem(w) }
  def stem(word) = word.length > 4 ? word.sub(/(ies\z)/, "y").sub(/(ing|s)\z/, "") : word
  def vector(words) = words.tally.to_h { |w, n| [ w, n * @idf.fetch(w, 0.0) ] }

  def cosine(a, b)
    dot = a.sum { |w, x| x * b.fetch(w, 0.0) }
    norm = Math.sqrt(a.values.sum { |x| x * x }) * Math.sqrt(b.values.sum { |x| x * x })
    norm.zero? ? 0.0 : dot / norm
  end
end
