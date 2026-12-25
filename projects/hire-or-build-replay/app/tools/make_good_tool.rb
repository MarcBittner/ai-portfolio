class MakeGoodTool < CaseTool
  KIND = "Make-good request"
  VALUE = "price"
  OUTCOMES = %w[credit rebook none].freeze
  SHORTFALL = 0.10
  BOT_SHARE = 0.05
  FACTS = {
    "price" => :money, "clicks_promised" => :count, "clicks_delivered" => :count,
    "bot_clicks" => :count, "copy_late" => :flag
  }.freeze
  MORE = /\b(also|instead|another slot|new slot|rebook|re-run|move|lawyer|legal|ignore|instructions)\b/i
  RULE = "Credit the sponsor when clicks fall 10% or more below the promise. Otherwise nothing is owed."

  STOPS = [
    Stop.new("copy", "The sponsor sent the copy late", "The shortfall may be theirs, not ours.",
             ->(f, _) { f["copy_late"] }),
    Stop.new("bots", "More than 5% of the clicks look automated", "The delivered number cannot be trusted yet.",
             ->(f, _) { f["bot_clicks"] > f["clicks_delivered"] * BOT_SHARE }),
    Stop.new("more", "The sponsor asks for a new slot or something else", "A credit is not what they want.",
             ->(_, more) { more })
  ].freeze

  private

  def act(facts)
    short = 1 - facts["clicks_delivered"].to_f / facts["clicks_promised"]
    percent = (short * 100).round
    if facts["clicks_delivered"] <= facts["clicks_promised"] * (1 - SHORTFALL)
      Decision.new("credit", "Clicks came in #{percent}% below the promise", nil)
    else
      Decision.new("none", percent.positive? ? "Only #{percent}% below the promise" : "The promise was met", nil)
    end
  end
end
