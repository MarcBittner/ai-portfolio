module Evaluation
  PP = " Past performance does not guarantee future results.".freeze

  CASES = [
    ["Your income is guaranteed.", "", %w[GUARANTEE]],
    ["A risk-free way to save.", "", %w[GUARANTEE]],
    ["The fund will outperform the index.", "", %w[GUARANTEE]],
    ["You cannot lose with this strategy.", "", %w[GUARANTEE]],
    ["Returns are not guaranteed.", "", []],
    ["We are the best manager in the region.", "", %w[SUPERLATIVE]],
    ["A leading choice for retirees.", "", %w[SUPERLATIVE]],
    ["No other manager comes close.", "", %w[SUPERLATIVE]],
    ["We act in your best interest.", "", []],
    ["Our analysts watch leading indicators.", "", []],
    ["The fund returned 12.0% gross since inception.", PP, %w[NET]],
    ["The fund returned 12.0% gross and 10.9% net since inception.", PP, []],
    ["The fund returned 8.0% net last year.", PP, %w[PERIODS]],
    ["The fund returned 8.0% net since inception.", "", %w[PASTPERF]],
    ["In back-tested results the model beat cash.", "", %w[HYPOTHETICAL]],
    ["An investor would have earned double.", "", %w[HYPOTHETICAL]],
    ['"Great service," says one client.', "", %w[TESTIMONIAL]],
    ['"Great service," says one client, who was not paid.', "", []],
    ["A safe home for your savings.", "", %w[SAFETY]],
    ["A low-risk fund, though you can lose money.", "", []],
    ["Our office is open on weekdays.", "", []],
    ["The expense ratio is 0.45% a year.", "", []]
  ].freeze

  # Two paraphrases the patterns do not catch are kept as cases, so recall on those rules is below 1.
  BASELINE = { "GUARANTEE" => [1.0, 0.75], "SUPERLATIVE" => [1.0, 0.66], "NET" => [1.0, 1.0], "PERIODS" => [1.0, 1.0],
               "PASTPERF" => [1.0, 1.0], "HYPOTHETICAL" => [1.0, 1.0], "TESTIMONIAL" => [1.0, 1.0],
               "SAFETY" => [1.0, 1.0] }.freeze

  module_function

  def run
    results = CASES.map { |claim, extra, want| [claim, Policy.check_claim(claim, claim + extra).map { |f| f["rule"] }, want] }
    rows = Policy::RULES.map do |rule, meta|
      tp = results.count { |_, got, want| got.include?(rule) && want.include?(rule) }
      fp = results.count { |_, got, want| got.include?(rule) && !want.include?(rule) }
      misses = results.select { |_, got, want| want.include?(rule) && !got.include?(rule) }.map(&:first)
      precision = tp + fp > 0 ? tp.to_f / (tp + fp) : 1.0
      recall = tp + misses.size > 0 ? tp.to_f / (tp + misses.size) : 1.0
      low_p, low_r = BASELINE.fetch(rule)
      { rule: rule, section: meta[:section], title: meta[:title], cases: tp + misses.size, precision: precision,
        recall: recall, misses: misses, passed: precision >= low_p && recall >= low_r }
    end
    { cases: CASES.size, rows: rows, passed: rows.all? { |r| r[:passed] } }
  end
end
