# A team lead's request for headcount and the tool that might stand in for it.
class Ask
  Item = Data.define(:id, :team, :role, :people_asked, :quote, :tool, :tool_name, :act_words, :defaults)

  ALL = [
    Item.new(
      id: "support", team: "Customer support", role: "support specialist", people_asked: 1,
      quote: "We are behind every Friday. Refunds alone eat a person. I need one more specialist.",
      tool: RefundTool, tool_name: "refund tool", act_words: "refund",
      defaults: { people: 3, case_hours: 26, growth: 4, tolerance: 2, approve_minutes: 2, fix_minutes: 30,
                  limit: 500, hire_cost: 78_000, build_days: 10, upkeep_hours: 2 }
    ),
    Item.new(
      id: "adops", team: "Ad operations", role: "ad operations coordinator", people_asked: 1,
      quote: "Make-goods are killing us. Every sponsor who misses their clicks wants an answer the same day.",
      tool: MakeGoodTool, tool_name: "make-good tool", act_words: "answer",
      defaults: { people: 2, case_hours: 26, growth: 4, tolerance: 2, approve_minutes: 2, fix_minutes: 45,
                  limit: 2500, hire_cost: 82_000, build_days: 6, upkeep_hours: 1 }
    )
  ].freeze

  def self.find(id) = ALL.find { _1.id == id }
end
