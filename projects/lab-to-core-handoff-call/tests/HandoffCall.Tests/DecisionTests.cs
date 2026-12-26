using Xunit;
using static HandoffCall.Tests.Make;

namespace HandoffCall.Tests;

public class DecisionTests
{
    static readonly Commit[] One = [Commit("a1", 1, "Ana", "src/x.cs")];

    static Capability Needing(string id, double hours, int labDays = 0, double yearly = 100_000, Basis basis = Basis.Signed, Commit[]? waiting = null) =>
        Capability(id, commits: One, criteria: [Needs("A", ["src/"])], checks: [Check("a", ["A"], hours, labDays > 0 ? "mac" : null, labDays)],
            yearly: yearly, basis: basis, waiting: waiting);

    static CapabilityView View(Review r, string id) => r.Capabilities.Single(c => c.Id == id);

    [Fact]
    public void Working_days_leave_out_weekends_closed_days_and_the_opening_itself()
    {
        Assert.Equal(9, Decision.Make(Workspace(Needing("x", 1))).WorkingDays);
        Assert.Equal(8, Decision.Make(Workspace(Needing("x", 1)) with { ClosedDays = [Day(6), Day(9)] }).WorkingDays);
    }

    [Fact]
    public void The_opening_goes_to_the_most_valuable_one_that_can_be_proved_in_time()
    {
        // Signed 60%: big is worth 600k but needs 12 lab days of 9. Mid 300k and small 60k fit.
        var r = Decision.Make(Workspace(Needing("small", 10), Needing("big", 10, labDays: 12, yearly: 1_000_000), Needing("mid", 20, yearly: 500_000)));
        Assert.Equal("mid", r.Chosen);
        Assert.Equal(3, View(r, "big").DaysShort);
        Assert.Contains("More people would not help", View(r, "big").Lever);
        // Waiting 28 days for 600,000 a year.
        Assert.Equal(600_000 * 28 / 365.0, View(r, "big").WaitCost, 0);
    }

    [Fact]
    public void A_date_missed_for_lack_of_hours_says_how_many_would_do()
    {
        // 100 h in 9 days: 12 h a day is needed (100 / 12 = 8.3 -> 9 days); 11 h a day takes 10.
        var r = Decision.Make(Workspace(Needing("x", 100)));
        Assert.Null(r.Chosen);
        Assert.Contains("12 hours a day", View(r, "x").Lever);
    }

    [Fact]
    public void Work_that_no_team_could_do_in_time_is_not_blamed_on_a_lab() =>
        // 5,000 h in 9 days need 556 h a day.
        Assert.Equal("It would take more than 200 hours a day to make the date.", View(Decision.Make(Workspace(Needing("x", 5000, yearly: 5_000_000))), "x").Lever);

    [Fact]
    public void What_costs_more_to_prove_than_it_is_likely_to_earn_is_stopped()
    {
        // 40,000 a year on a guess counts as 2,000; 30 h at 100 cost 3,000. With a customer who asked it counts as 10,000.
        Assert.Equal(Call.Stop, View(Decision.Make(Workspace(Needing("x", 30, yearly: 40_000, basis: Basis.Guess))), "x").Call);
        Assert.Equal(Call.Take, View(Decision.Make(Workspace(Needing("x", 30, yearly: 40_000, basis: Basis.Asked))), "x").Call);
    }

    [Fact]
    public void The_last_safe_merge_leaves_room_for_the_checks()
    {
        // 3 lab days before Fri 15 Jan are 12, 13 and 14 Jan, so the last merge is Mon 11 Jan.
        Assert.Equal(Day(11), View(Decision.Make(Workspace(Needing("x", 5, labDays: 3))), "x").LastMerge);
    }

    [Fact]
    public void A_waiting_change_that_reopens_proof_is_held_when_it_costs_the_date()
    {
        var c = Capability("x", commits: One, criteria: [Needs("A", ["src/"]), Needs("B", ["lib/"])], runs: [Run("r", "A", "a1", 1)],
            checks: [Check("a", ["A"], 5, "mac", 6), Check("b", ["B"], 5, "mac", 5)],
            waiting: [Commit("w1", 4, "agent-7", "src/x.cs"), Commit("w2", 4, "Ana", "docs/x.md"), Commit("w3", 4, "Ana", "lib/x.cs")]);
        var w = View(Decision.Make(Workspace(c)), "x").Waiting;
        Assert.Equal(["Hold", "Merge now", "Merge before the runs"], w.Select(x => x.Verdict));
        Assert.Equal((5.0, 6), (w[0].ExtraHours, w[0].ExtraDays));
        Assert.Equal(["A"], w[0].Reopens);
        Assert.Empty(w[2].Reopens);
    }

    [Fact]
    public void The_one_left_over_takes_the_next_opening_when_it_fits_after_the_first()
    {
        var r = Decision.Make(Workspace(Needing("first", 50, yearly: 900_000), Needing("second", 50), Needing("third", 10, yearly: 90_000)));
        Assert.Equal([Call.Take, Call.Next, Call.Later], r.Capabilities.Select(c => c.Call));
    }

    [Fact]
    public void Lost_ticks_are_counted_by_who_made_the_change()
    {
        var c = Capability("x", commits: [Commit("a1", 1, "Ana", "src/x.cs"), Commit("b2", 2, "agent-7", "src/x.cs"), Commit("c3", 3, "Ana", "lib/x.cs")],
            criteria: [Needs("A", ["src/"]), Needs("B", ["lib/"])], runs: [Run("r", "A", "a1", 1), Run("s", "B", "a1", 1)],
            checks: [Check("ab", ["A", "B"], 1)]);
        var v = View(Decision.Make(Workspace(c)), "x");
        Assert.Equal((2, 0, 1, 1), (v.Ticked, v.Proved, v.LostToAgents, v.LostToPeople));
    }
}
