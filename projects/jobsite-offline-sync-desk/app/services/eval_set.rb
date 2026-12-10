# Hand-labelled cases for the two decisions that must never be wrong.
module EvalSet
  CUR = { "status" => "open", "assignee" => "Dev", "title" => "Outlets" }.freeze
  OLD = { "status" => 5, "assignee" => 5, "title" => 5 }.freeze

  def self.m(kind, expected, changes, seqs: OLD, base: 5, current: CUR, deleted: false)
    { kind: kind, expected: expected,
      actual: -> { Merge.decide(current: current, field_seqs: seqs, base_seq: base, changes: changes, deleted: deleted).outcome } }
  end

  def self.c(proposal, expected)
    { kind: "api contract", expected: expected,
      actual: -> { Contract.check(Contract::PROPOSALS.fetch(proposal)[1])["compatible"] ? "compatible" : "breaking" } }
  end

  CASES = [
    m("clean write", "applied", { "status" => "done" }),
    m("clean write", "applied", { "title" => "Outlets rm 210", "assignee" => "Priya" }),
    m("clean write", "noop", { "status" => "open" }),
    m("auto merge", "merged", { "assignee" => "Priya" }, seqs: OLD.merge("status" => 6)),
    m("auto merge", "merged", { "title" => "New" }, seqs: OLD.merge("assignee" => 9)),
    m("conflict", "conflict", { "status" => "done" }, seqs: OLD.merge("status" => 6), current: CUR.merge("status" => "blocked")),
    m("conflict", "conflict", { "status" => "done", "title" => "New" }, seqs: OLD.merge("status" => 6), current: CUR.merge("status" => "blocked")),
    m("conflict", "noop", { "status" => "done" }, seqs: OLD.merge("status" => 6), current: CUR.merge("status" => "done")),
    m("deleted task", "conflict", { "status" => "done" }, deleted: true),
    c("add_priority", "compatible"),
    c("rename_assignee", "breaking"),
    c("send_blocked", "breaking"),
    c("seq_as_string", "breaking")
  ].freeze

  def self.run
    CASES.map { |k| k.slice(:kind, :expected).merge(actual: k[:actual].call) }.group_by { |r| r[:kind] }.map do |kind, rows|
      { kind: kind, total: rows.size, passed: rows.count { |r| r[:actual] == r[:expected] } }
    end
  end
end
