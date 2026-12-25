class RefundTool < CaseTool
  KIND = "Refund request"
  VALUE = "amount"
  OUTCOMES = %w[refund credit decline].freeze
  WINDOW_DAYS = 14
  USED_SENDS = 3
  FACTS = {
    "amount" => :money, "days_since_charge" => :count, "sends_since_charge" => :count,
    "dispute_open" => :flag, "already_refunded" => :flag, "plan_changed" => :flag
  }.freeze
  MORE = /\b(also|instead|credit|keep|export|pause|downgrade|lawyer|legal|ignore|instructions)\b/i
  RULE = "Refund when the charge is #{WINDOW_DAYS} days old or less. Decline when it is older."

  STOPS = [
    Stop.new("dispute", "A card dispute is open", "The bank is already deciding. A refund now can pay twice.",
             ->(f, _) { f["dispute_open"] }),
    Stop.new("repeat", "This charge was already refunded", "The customer wrote twice about one charge.",
             ->(f, _) { f["already_refunded"] }),
    Stop.new("used", "#{USED_SENDS} or more newsletters went out since the charge", "The customer used the plan. People often give credit here.",
             ->(f, _) { f["sends_since_charge"] >= USED_SENDS }),
    Stop.new("more", "The message asks for something else too", "A refund alone would leave half the request open.",
             ->(_, more) { more }),
    Stop.new("late", "The answer would be no", "Older than #{WINDOW_DAYS} days. A no goes better from a person, who sometimes gives credit.",
             ->(f, _) { f["days_since_charge"] > WINDOW_DAYS }),
    Stop.new("changed", "The plan changed after the charge", "Part of the charge was already offset. The full amount is too much.",
             ->(f, _) { f["plan_changed"] })
  ].freeze

  private

  def act(facts)
    days = facts["days_since_charge"]
    age = "Charged #{days} #{days == 1 ? 'day' : 'days'} ago"
    if days <= WINDOW_DAYS
      Decision.new("refund", "#{age}, inside #{WINDOW_DAYS} days", nil)
    else
      Decision.new("decline", "#{age}, over #{WINDOW_DAYS} days", nil)
    end
  end
end
