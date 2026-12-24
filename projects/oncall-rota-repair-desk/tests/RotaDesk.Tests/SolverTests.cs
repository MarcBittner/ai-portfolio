using RotaDesk;
using Xunit;

namespace RotaDesk.Tests;

public class SolverTests
{
    static CheckResult Solved(Plan p, Goal g, out Solution s) => Checker.Check(p with { Rota = (s = Solver.Solve(p, g)).Rota });

    [Fact]
    public void A_sound_rota_is_left_alone()
    {
        var p = Make.Even();
        Assert.Equal(p.Rota, Solver.Solve(p, Goal.LeastChange).Rota);
    }

    [Fact]
    public void One_absence_is_repaired_with_one_new_name()
    {
        // B is out in week 1. C and D are free, but both are on in week 2, so whoever steps in breaks the rest rule there.
        // With E spare, E takes the seat and nobody else moves.
        var p = Make.Even(2);
        p = p with { Team = [.. p.Team, Make.Person("E", Make.Toronto, ["Billing"])] };
        p = p.Change("B", e => e with { Away = [new(new(2027, 2, 2), new(2027, 2, 2))] });
        var r = Solved(p, Goal.LeastChange, out var s);
        Assert.True(r.Ok);
        Assert.Equal(p.Seat(0, 0, 1, "E").Rota, s.Rota);
    }

    [Fact]
    public void No_rule_is_broken_to_fill_a_seat()
    {
        // Three people, two seats a week, no back-to-back weeks: week 2 can only ever have one of them.
        var p = Make.Even(2) with { Apps = [Make.App("Billing", 15, night: 0)] };
        p = p with { Team = [.. p.Team.Where(e => e.Name != "D")] };
        p = p.Change("R", e => e with { MaxWeeks = 2 });
        p = p with { Rota = [p.Rota[0], new(new("C", null), p.Rota[1].Night)] };
        var r = Solved(p, Goal.LeastChange, out var s);
        Assert.True(s.Proven);
        Assert.Equal(["EMPTY"], r.Findings.Select(f => f.Code));
        Assert.Equal((0, 1), (r.Holes, r.EmptySeats));
    }

    [Fact]
    public void The_only_person_who_can_fix_it_covers_every_other_week_and_the_rest_are_holes()
    {
        // Only A knows Billing by day. Rest rule: weeks 1 and 3, or 2 and 4. Two holes is the best there is.
        var p = Make.Even();
        foreach (var n in new[] { "B", "C", "D" }) p = p.Change(n, e => e with { CanFix = [], MaxNightWeeks = 0 });
        var r = Solved(p.Change("A", e => e with { MaxNightWeeks = 0 }), Goal.Cheapest, out var s);
        Assert.Equal(2, s.Holes);
        Assert.Equal(2, r.Holes);
    }

    [Fact]
    public void Weeks_already_worked_stay_and_still_count()
    {
        // R drops out of week 2. Unlocked, swapping the pairs in every week works. With week 1 worked, P and Q must rest in
        // week 2, so S is the only one left for nights there and the backup seat stays empty.
        var p = Make.Even(2).Change("R", e => e with { Away = [new(new(2027, 2, 10), new(2027, 2, 10))] });
        foreach (var n in new[] { "A", "B", "C", "D" }) p = p.Change(n, e => e with { MaxNightWeeks = 0 });
        Assert.Equal((0, 0), (Solved(p, Goal.LeastChange, out _).Holes, Solved(p, Goal.LeastChange, out _).EmptySeats));
        var locked = Solved(p with { LockedWeeks = 1 }, Goal.Fairest, out var s);
        Assert.Equal(p.Rota[0], s.Rota[0]);
        Assert.Equal((0, 1), (locked.Holes, locked.EmptySeats));
        Assert.Equal("S", s.Rota[1].Night.Primary);
    }

    [Fact]
    public void Fairest_gives_the_calls_to_whoever_carried_least_before()
    {
        var p = Make.Even(1).Change("A", e => e with { LoadBefore = 30 }).Change("B", e => e with { LoadBefore = 20 });
        var s = Solver.Solve(p, Goal.Fairest);
        Assert.Equal(["C", "D"], new[] { s.Rota[0].Day.Primary, s.Rota[0].Day.Secondary }.Order());
        Assert.Equal(p.Rota, Solver.Solve(p, Goal.LeastChange).Rota);
    }

    [Fact]
    public void Cheapest_picks_the_lowest_standby_and_rate()
    {
        var p = Make.Even(1).Change("A", e => e with { HourlyRate = 90 }).Change("B", e => e with { StandbyPerWeek = 300 });
        var s = Solver.Solve(p, Goal.Cheapest);
        // B is out on standby. A would cost 180 on calls as primary but nothing extra as backup.
        Assert.NotEqual("A", s.Rota[0].Day.Primary);
        Assert.DoesNotContain("B", new[] { s.Rota[0].Day.Primary, s.Rota[0].Day.Secondary });
    }
}
