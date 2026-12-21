require "test_helper"

class ServicesTest < ActiveSupport::TestCase
  test "overloaded developer is relieved without breaking skill fit" do
    before = Planner.loads(Planner::TASKS).find { |l| l[:name] == "Ben" }
    assert before[:over]
    after = Planner.rebalance(Planner::TASKS)
    refute after[:loads].find { |l| l[:name] == "Ben" }[:over]
    moved = after[:tasks].select { |t| t[:owner] != Planner::TASKS.find { |o| o[:id] == t[:id] }[:owner] }
    moved.each { |t| assert Planner::LEVEL[Planner::MEMBERS[t[:owner]][:level]] >= Planner::LEVEL[t[:min_level]] }
  end

  test "junior on senior-level work gets a pairing note, QA overload is left open" do
    assert_match(/T2/, Planner.pairings(Planner::TASKS).first)
    assert Planner.rebalance(Planner::TASKS)[:unresolved].any? { |m| m.start_with?("Eli") }
  end

  test "estimate is not defensible with every item, and cuts the widest optional items first" do
    all = Rom::ITEMS.map { |i| i[:id] }
    e = Rom.estimate(all)
    assert_equal "over budget even at P50", e[:verdict]
    assert_equal ["Legacy data migration", "Reporting dashboard"], e[:cut][:drop]
    assert e[:cut][:fits]
    assert_equal "defensible", Rom.estimate(%w[auth export])[:verdict]
  end

  test "review findings and verdicts" do
    by = Review::PRS.to_h { |p| [p[:id], Review.findings(p)] }
    assert_empty by["PR-41"]
    assert_includes by["PR-42"], :secret
    assert_equal "Blocked", Review.verdict(by["PR-42"])
    assert_equal "Changes requested", Review.verdict(by["PR-43"])
    assert_equal "Ready to merge", Review.verdict(by["PR-44"])
  end

  test "a model note that omits a finding is rejected" do
    found = ["hard-coded secret", "AI use not disclosed"]
    assert Review.accepted?("Move the hard-coded secret out, and note your AI use: AI use not disclosed.", found)
    refute Review.accepted?("Looks fine overall.", found)
  end

  test "labelled cases all pass" do
    assert EvalSet.run.all? { |r| r[:passed] == r[:total] }
  end
end
