using RotaDesk;
using Xunit;

namespace RotaDesk.Tests;

/// <summary>The guided path on the sample, and the answers a manager acts on.</summary>
public class AdvisorTests
{
    static readonly Plan P = Sample.Plan();

    [Fact]
    public void The_sample_looks_full_and_breaks_in_four_ways()
    {
        var c = Checker.Check(P);
        Assert.Equal(0, c.EmptySeats);
        Assert.Equal(["CLOCK", "NOBODY", "RESPONSE", "HOURS"], c.Findings.Select(f => f.Code));
        Assert.Equal(7447.5, c.Cost);
    }

    [Fact]
    public void The_clock_change_has_no_rota_until_the_handover_is_held_on_india_time()
    {
        var before = Advisor.Repair(P);
        Assert.Equal(5, before.Options[0].Check.Holes);
        // Even the best attempt keeps every contract: only seats and promises are missing.
        Assert.All(before.Options.SelectMany(o => o.Check.Findings), f => Assert.Contains(f.Code, new[] { "NOBODY", "RESPONSE", "EMPTY" }));
        var way = before.WaysOut[0];
        Assert.Equal(("handover", 0, 0), (way.Kind, way.HolesLeft, way.EmptyLeft));

        var after = Advisor.Repair(way.Plan);
        Assert.Empty(after.WaysOut);
        Assert.All(after.Options, o => Assert.True(o.Check.Ok && o.Proven));
        Assert.Equal(after.Options.Min(o => o.SeatsChanged), after.Options[0].SeatsChanged);
        Assert.Equal(after.Options.Min(o => o.Check.Cost), after.Options[2].Check.Cost);
        Assert.True(after.Options[1].HeaviestLoad < after.Options[0].HeaviestLoad);
    }

    [Fact]
    public void A_training_lever_uses_the_trainees_own_hours_and_starts_later()
    {
        var q = Advisor.Train(P, "Elise Tran", "Claims Intake");
        var e = q.Team.Single(x => x.Name == "Elise Tran");
        Assert.Equal((126.0, 2), (e.SupportHours, e.ReadyFromWeek["Claims Intake"]));
        Assert.False(Checker.CanFix(e, "Claims Intake", 0));
        Assert.True(Checker.CanFix(e, "Claims Intake", 1));
        Assert.Equal(3, Advisor.Train(P, "Owen Pryce", "Claims Intake").Team.Single(x => x.Name == "Owen Pryce").ReadyFromWeek["Claims Intake"]);
    }

    [Fact]
    public void A_new_client_is_answered_for_each_service_level()
    {
        var p = Advisor.Repair(P).WaysOut[0].Plan;
        var clinic = new App { Name = "Clinic Scheduling", Client = "Lakeshore Clinics", DayCalls = 1, NightCalls = 1, HoursPerCall = 2 };
        var a = Advisor.NewClient(p, clinic, ["Marcus Oyelaran", "Dana Whitlock", "Ananya Rao", "Meera Nair"]);
        Assert.Equal(0, a.HolesToday);
        Assert.Equal([15, 60, 0], a.Terms.Select(t => t.ResponseMinutes));
        Assert.Equal(0, a.Terms[2].Holes);
        Assert.Equal(0, a.Terms[2].ExtraCost);
        Assert.True(a.Terms[0].Holes > 0 && a.Terms[1].Holes > 0);
        Assert.Equal(0, a.Terms[1].WaysOut[0].HolesLeft);
        Assert.All(a.Terms[0].WaysOut, w => Assert.True(w.HolesLeft > 0));
        // A way out is a promise about a plan, so the plan must keep it.
        var way = a.Terms[1].WaysOut[0];
        Assert.Equal(0, Advisor.Repair(way.Plan).Options[0].Check.Holes);
    }

    [Fact]
    public void Losing_the_only_fixer_is_the_weak_point_and_training_a_second_one_mends_it()
    {
        // By day only A knows Billing, two weeks of four. Losing anyone else changes nothing for the client.
        var p = Make.Even();
        foreach (var n in new[] { "B", "C", "D" }) p = p.Change(n, e => e with { CanFix = [], MaxNightWeeks = 0 });
        p = p.Change("A", e => e with { MaxNightWeeks = 0 }).Change("B", e => e with { Learning = ["Billing"] });
        var w = Advisor.WeakPoints(p);
        Assert.Equal(2, w.HolesToday);
        Assert.Equal(("A", 4), (w.Losses[0].Name, w.Losses[0].Holes));
        Assert.Equal(("B", "Billing", 16.0), (w.Best!.Name, w.Best.App, w.Best.Hours));
    }

    [Fact]
    public void Candidates_say_what_each_person_would_break()
    {
        var p = Make.Even(2);
        var c = Advisor.Candidates(p, new(0, 0, 0)).ToDictionary(x => x.Name);
        Assert.True(c["A"].Ok && c["A"].Current);
        Assert.Contains("two weeks running", Assert.Single(c["C"].Problems));
        Assert.Contains("two seats", Assert.Single(c["B"].Problems));
        Assert.Contains(c["R"].Problems, x => x.Contains("outside R's contract"));
    }

    [Fact]
    public void The_largest_allowed_plan_still_answers()
    {
        var rng = new Random(3);
        var apps = Enumerable.Range(0, Validate.MaxApps).Select(i => Make.App("App" + i, i % 3 == 0 ? 15 : 60, hours: 0.5)).ToList();
        var p = new Plan
        {
            Start = new(2027, 3, 1), Weeks = Validate.MaxWeeks, Budget = 1, Apps = apps,
            Team = [.. Enumerable.Range(0, Validate.MaxPeople).Select(i => Make.Person("E" + i, i % 2 == 0 ? Make.Toronto : Make.India,
                [.. apps.Where(_ => rng.Next(3) > 0).Select(a => a.Name)]) with { LoadBefore = rng.Next(60), ProjectHours = rng.Next(150) })],
            Rota = [.. Enumerable.Range(0, Validate.MaxWeeks).Select(_ => new RotaWeek(new(), new()))],
        };
        Assert.Empty(Validate.Plan(p));
        var clock = System.Diagnostics.Stopwatch.StartNew();
        var r = Advisor.Repair(p);
        var repair = clock.Elapsed;
        Advisor.WeakPoints(p);
        // Wide limits: this catches a search that does not end, and the test machine is often busy.
        Assert.True(repair.TotalSeconds < 60 && clock.Elapsed.TotalSeconds < 150, $"repair {repair}, both {clock.Elapsed}");
        string[] soft = ["NOBODY", "RESPONSE", "EMPTY"];
        Assert.All(r.Options.SelectMany(o => o.Check.Findings), f => Assert.Contains(f.Code, soft));
    }

    [Fact]
    public void A_seat_outside_the_contract_is_named_even_when_the_same_person_already_breaks_it_elsewhere()
    {
        // From 14 March the night starts at 05:30 in India. P is already on in week 2, so week 4 is the second breach, not a free seat.
        var p = Make.Even() with { Start = new(2027, 3, 1) };
        p = p with { Rota = [new(new("A", "B"), new()), new(new("C", "D"), new("P", "Q")), new(new("A", "B"), new()), new(new("C", "D"), new("R", "S"))] };
        var c = Advisor.Candidates(p, new(3, 1, 0)).Single(x => x.Name == "P");
        Assert.False(c.Ok);
        Assert.Contains(c.Problems, x => x.Contains("outside"));
    }

    [Fact]
    public void Business_hours_is_a_no_when_nobody_in_the_team_can_fix_the_application()
    {
        var a = Advisor.NewClient(Make.Even(), Make.App("Clinic", 15), []);
        Assert.Equal(1, a.Terms[2].Holes);
        Assert.Contains("Nobody in the team can fix Clinic", a.Terms[2].Broken);
        Assert.Equal(0, Advisor.NewClient(Make.Even(), Make.App("Clinic", 15), ["A"]).Terms[2].Holes);
    }

    [Fact]
    public void Every_application_in_the_sample_has_someone_who_can_fix_it() =>
        Assert.All(P.Apps, a => Assert.Contains(P.Team, e => e.CanFix.Contains(a.Name)));
}
