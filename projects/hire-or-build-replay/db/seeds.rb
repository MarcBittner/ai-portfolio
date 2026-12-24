# Eight invented weeks of closed cases for two teams, the same on every install.
rng = Random.new(20_25)
between = ->(low, high) { rng.rand(low..high) }
pick = ->(list) { list[rng.rand(list.size)] }

papers = %w[Harborlight Slowbread Tidepool Fieldnotes Coldframe Longtable Papermoon Northlane Quietcar Saltmarsh Ledgerline Dogear]
plans = [39.0, 49.0, 49.0, 99.0, 99.0, 109.0]
yearly = [948.0, 1068.0, 1188.0]

plain = ["Hi, I was charged for %s and did not mean to renew. Please refund it.",
         "We stopped publishing %s. Can I get my money back for this month?",
         "Please refund the last charge on %s. I forgot to cancel.",
         "%s was billed yesterday but we closed the project. Refund please."]
extra = ["Refund %s please, and also send me an export of my subscribers before you close it.",
         "Can I move %s to the smaller plan instead and get the difference back?",
         "Please pause %s until spring and give me credit for the rest.",
         "I want a refund for %s but keep the archive online."]
bank = "I told my bank about the charge for %s. Please refund me."
twice = "Following up on my refund for %s, I have not seen it yet."
upgrade = "I upgraded %s last week and was charged the full price. Please refund the charge."

facts = lambda do |**change|
  { "amount" => pick.(plans), "days_since_charge" => between.(0, 12), "sends_since_charge" => between.(0, 2),
    "dispute_open" => false, "already_refunded" => false, "plan_changed" => false }.merge(change.transform_keys(&:to_s))
end
rows = []
add = lambda do |team, week, kind, minutes, message = nil, case_facts = nil, outcome = nil|
  rows << { team:, week:, kind:, minutes:, message: message && format(message, pick.(papers)), facts: case_facts, outcome: }
end
refund = ->(week, minutes, message, case_facts, outcome) { add.("support", week, "Refund request", minutes, message, case_facts, outcome) }

(1..8).each do |week|
  between.(112, 124).times { refund.(week, between.(9, 18), pick.(plain), facts.(), "refund") }
  between.(9, 13).times { refund.(week, between.(16, 30), pick.(plain), facts.(days_since_charge: between.(15, 60)), rng.rand < 0.6 ? "decline" : "credit") }
  between.(5, 8).times { refund.(week, between.(16, 30), pick.(plain), facts.(sends_since_charge: between.(3, 9)), rng.rand < 0.6 ? "credit" : "refund") }
  between.(3, 5).times { refund.(week, between.(20, 34), pick.(extra), facts.(), rng.rand < 0.8 ? "credit" : "refund") }
  between.(1, 3).times { refund.(week, between.(20, 40), bank, facts.(dispute_open: true), "decline") }
  between.(1, 3).times { refund.(week, between.(10, 20), twice, facts.(already_refunded: true), "decline") }
  between.(4, 7).times { refund.(week, between.(16, 30), pick.(plain), facts.(amount: pick.(yearly)), rng.rand < 0.7 ? "refund" : "credit") }

  between.(48, 56).times { add.("support", week, "Sending domain setup", between.(14, 34)) }
  between.(35, 41).times { add.("support", week, "List import review", between.(12, 28)) }
  between.(62, 72).times { add.("support", week, "Login and access", between.(4, 12)) }
  between.(52, 60).times { add.("support", week, "How do I", between.(5, 13)) }
end
# The mid-month upgrade was launched in week 7, so no earlier case shows it.
[7, 7, 8].each { |week| refund.(week, between.(22, 32), upgrade, facts.(plan_changed: true), "credit") }

short = ["%s promised us more clicks than this. What can you do?", "We are under the number we booked in %s. Please check.",
         "The %s send came in low for us. How do we settle it?"]
slot = ["%s came in low. Can we get another slot next month?", "We would rather re-run in %s than take money back."]
campaign = lambda do |ratio, **change|
  promised = between.(8, 60) * 25
  { "price" => between.(6, 24) * 100.0, "clicks_promised" => promised, "clicks_delivered" => (promised * ratio).round,
    "bot_clicks" => 0, "copy_late" => false }.merge(change.transform_keys(&:to_s))
end
good = ->(week, minutes, message, case_facts, outcome) { add.("adops", week, "Make-good request", minutes, message, case_facts, outcome) }

(1..8).each do |week|
  between.(9, 12).times { good.(week, between.(12, 22), pick.(short), campaign.(between.(55, 88) / 100.0), "credit") }
  between.(4, 6).times { good.(week, between.(8, 16), pick.(short), campaign.(between.(93, 108) / 100.0), "none") }
  between.(1, 2).times { good.(week, between.(25, 40), pick.(short), campaign.(between.(60, 85) / 100.0, copy_late: true), "none") }
  between.(1, 3).times { good.(week, between.(25, 45), pick.(slot), campaign.(between.(60, 85) / 100.0), "rebook") }
  1.times do
    case_facts = campaign.(between.(95, 105) / 100.0)
    good.(week, between.(30, 45), pick.(short), case_facts.merge("bot_clicks" => (case_facts["clicks_delivered"] * 0.2).round), "credit")
  end
  between.(42, 48).times { add.("adops", week, "Chasing sponsor copy", between.(10, 30)) }
  between.(36, 42).times { add.("adops", week, "Placement scheduling", between.(14, 30)) }
  between.(23, 28).times { add.("adops", week, "Campaign reporting", between.(25, 45)) }
  between.(16, 20).times { add.("adops", week, "Rate negotiation", between.(25, 55)) }
  between.(10, 14).times { add.("adops", week, "Invoice questions", between.(12, 36)) }
end

WorkItem.delete_all
rows.sort_by.with_index { |row, i| [row[:week], i] }.each_slice(500) { WorkItem.insert_all(_1) }
