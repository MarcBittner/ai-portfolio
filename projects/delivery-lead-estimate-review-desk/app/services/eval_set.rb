# Labelled cases checked on every run: expected findings per sample PR, and the estimate verdicts.
module EvalSet
  PR_EXPECT = {
    "PR-41" => [], "PR-42" => %i[secret tests undisclosed sensitive],
    "PR-43" => %i[tests deps], "PR-44" => []
  }.freeze

  def self.run
    pr_ok = Review::PRS.count { |p| Review.findings(p).sort_by(&:to_s) == PR_EXPECT[p[:id]].sort_by(&:to_s) }
    all = Rom::ITEMS.map { |i| i[:id] }
    rom_cases = [[all, "over budget even at P50"], [%w[auth export], "defensible"]]
    rom_ok = rom_cases.count { |ids, v| Rom.estimate(ids)[:verdict] == v }
    [{ kind: "PR findings", passed: pr_ok, total: Review::PRS.size },
     { kind: "estimate verdicts", passed: rom_ok, total: rom_cases.size }]
  end
end
