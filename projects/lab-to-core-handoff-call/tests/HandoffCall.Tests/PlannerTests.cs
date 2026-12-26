using Xunit;
using static HandoffCall.Tests.Make;

namespace HandoffCall.Tests;

public class PlannerTests
{
    static readonly Commit[] One = [Commit("a1", 1, "Ana", "src/x.cs")];

    static PlanView Plan(Capability c, double perDay = 10, int days = 9) => Planner.Best(c, perDay, days).Plan!;

    [Fact]
    public void One_check_that_proves_two_things_beats_two_cheaper_ones()
    {
        // A+B together 7 h; A alone 4 h, B alone 4 h.
        var p = Plan(Capability(commits: One, criteria: [Needs("A", ["src/"]), Needs("B", ["src/"])],
            checks: [Check("a", ["A"], 4), Check("b", ["B"], 4), Check("ab", ["A", "B"], 7)]));
        Assert.Equal(["ab"], p.Checks);
        Assert.Equal(7, p.Hours);
    }

    [Fact]
    public void The_price_of_a_fix_includes_the_proofs_it_reopens()
    {
        // B holds today. The fix for A is 5 h but touches B's file, so B must be shown again: 5 + 2 + 6 = 13 h, 1 + 1 days.
        var p = Plan(Capability(commits: One, criteria: [Needs("A", ["src/"]), Needs("B", ["lib/"])],
            runs: [Run("r", "A", "a1", 1, pass: false), Run("s", "B", "a1", 1)],
            checks: [Check("a", ["A"], 2), Check("b", ["B"], 6)], fixes: [Fix("f", "A", 5, "lib/y.cs")]));
        Assert.Equal(["f"], p.Fixes);
        Assert.Equal(["a", "b"], p.Checks);
        Assert.Equal(13, p.Hours);
        Assert.Equal((2, 1), (p.Days, p.TailDays));
    }

    [Fact]
    public void A_failure_with_no_fix_blocks_the_handoff()
    {
        var (plan, blocked) = Planner.Best(Capability(commits: One, criteria: [Needs("A", ["src/"])], runs: [Run("r", "A", "a1", 1, pass: false)],
            checks: [Check("a", ["A"], 2)]), 10, 9);
        Assert.Null(plan);
        Assert.Equal("A", Assert.Single(blocked).Split(':')[0]);
    }

    [Fact]
    public void An_optional_gap_is_carried_when_help_is_cheaper_than_proof_and_the_leader_can_overrule()
    {
        Capability With(string? choice) => Capability(commits: One, criteria: [Needs("A", ["src/"], must: false, support: 8, choice: choice)], checks: [Check("a", ["A"], 12)]);
        Assert.Equal(["A"], Plan(With(null)).Carried);
        Assert.Equal(["a"], Plan(With("prove")).Checks);
        Assert.Empty(Plan(With("prove")).Carried);
    }

    [Fact]
    public void A_lab_is_used_by_one_check_at_a_time()
    {
        // Mac lab 3 + 4 days in a row = 7 days, although the 10 hours fit in one.
        var p = Plan(Capability(commits: One, criteria: [Needs("A", ["src/"]), Needs("B", ["src/"])],
            checks: [Check("a", ["A"], 5, "mac", 3), Check("b", ["B"], 5, "mac", 4)]));
        Assert.Equal(7, p.Days);
        Assert.Equal(("mac", 7), (p.BusiestLab, p.BusiestLabDays));
    }

    [Fact]
    public void A_run_that_the_fix_does_not_touch_starts_beside_the_fix()
    {
        // The fix for A takes 40 h = 4 days. B's lab run of 7 days depends on other files, so it need not wait: 7 days, not 4 + 7.
        var c = Capability(commits: One, criteria: [Needs("A", ["src/"]), Needs("B", ["lib/"])], runs: [Run("r", "A", "a1", 1, pass: false)],
            checks: [Check("a", ["A"], 0, "load", 2), Check("b", ["B"], 0, "mac", 7)], fixes: [Fix("f", "A", 40, "src/x.cs")]);
        var p = Plan(c);
        Assert.Equal(7, p.Days);
        Assert.Equal(["b"], p.StartNow);
        // When the fix changes B's files as well, B has to wait.
        var late = Plan(c with { Fixes = [Fix("f", "A", 40, "src/x.cs", "lib/y.cs")] });
        Assert.Equal(11, late.Days);
        Assert.Empty(late.StartNow);
    }

    [Fact]
    public void Runs_before_and_after_the_fix_share_a_lab_in_turn()
    {
        // Fix 1 day. Mac lab: 5 days now, then 3 days for A = 8, although 1 + 3 would do without B.
        var p = Plan(Capability(commits: One, criteria: [Needs("A", ["src/"]), Needs("B", ["lib/"])], runs: [Run("r", "A", "a1", 1, pass: false)],
            checks: [Check("a", ["A"], 0, "mac", 3), Check("b", ["B"], 0, "mac", 5)], fixes: [Fix("f", "A", 10, "src/x.cs")]));
        Assert.Equal((8, 3), (p.Days, p.TailDays));
    }

    [Fact]
    public void A_dearer_plan_is_taken_when_only_it_meets_the_date()
    {
        var c = Capability(commits: One, criteria: [Needs("A", ["src/"])], checks: [Check("slow", ["A"], 2, "mac", 8), Check("fast", ["A"], 20)]);
        Assert.Equal(["slow"], Plan(c, days: 9).Checks);
        Assert.Equal(["fast"], Plan(c, days: 5).Checks);
    }

    [Fact]
    public void Reading_an_agents_test_does_not_replace_a_run_once_the_code_has_changed()
    {
        var own = Capability(commits: [Commit("a1", 1, "agent-7", "src/x.cs")], criteria: [Needs("A", ["src/"]), Needs("B", ["lib/"])],
            runs: [Run("r", "A", "a1", 1, by: "agent-7"), Run("s", "B", "a1", 1, pass: false)],
            checks: [Check("read", ["A"], 1, kind: "review"), Check("run", ["A"], 6), Check("b", ["B"], 1)],
            fixes: [Fix("f", "B", 1, "src/x.cs")]);
        Assert.Equal(["b", "run"], Plan(own).Checks.Order());
        Assert.Equal(["b", "read"], Plan(own with { Fixes = [Fix("f", "B", 1, "lib/z.cs")] }).Checks.Order());
    }

    [Fact]
    public void The_plan_is_the_cheapest_of_all_combinations_on_random_cases()
    {
        var random = new Random(380);
        for (var round = 0; round < 60; round++)
        {
            string[] ids = ["A", "B", "C", "D"];
            var c = Capability(commits: One,
                criteria: [.. ids.Select(i => Needs(i, [i + "/"], must: random.Next(2) == 0, support: random.Next(1, 12)))],
                runs: [.. ids.Where(_ => random.Next(2) == 0).Select(i => Run("r" + i, i, "a1", 1, pass: random.Next(3) > 0))],
                checks: [.. Enumerable.Range(0, 5).Select(i => Check("c" + i, [.. ids.Where(_ => random.Next(2) == 0)], random.Next(1, 12)))],
                fixes: [.. ids.Where(_ => random.Next(3) > 0).Select(i => Fix("f" + i, i, random.Next(1, 9), ids[random.Next(4)] + "/x"))]);
            var best = double.PositiveInfinity;
            var state = Evidence.Judge(c).ToDictionary(k => k.Id, k => k.State);
            for (var f = 0; f < 1 << c.Fixes.Count; f++)
                for (var k = 0; k < 1 << c.Checks.Count; k++)
                {
                    var fixes = c.Fixes.Where((_, i) => (f >> i & 1) == 1).ToList();
                    var checks = c.Checks.Where((_, i) => (k >> i & 1) == 1).ToList();
                    var cost = fixes.Sum(x => x.Hours) + checks.Sum(x => x.Hours);
                    var fits = true;
                    foreach (var need in c.Criteria)
                    {
                        var broken = state[need.Id] is CellState.Failed && !fixes.Any(x => x.Criteria.Contains(need.Id));
                        var holds = state[need.Id] is CellState.Holds && !fixes.Any(x => x.Touches[0].StartsWith(need.Id));
                        if (holds || !broken && checks.Any(x => x.Criteria.Contains(need.Id))) continue;
                        if (need.Must) fits = false; else cost += need.SupportHours;
                    }
                    if (fits) best = Math.Min(best, cost);
                }
            var plan = Planner.Best(c, 1000, 1000).Plan;
            Assert.Equal(best, plan is null ? double.PositiveInfinity : plan.Hours + plan.SupportHours);
        }
    }
}
