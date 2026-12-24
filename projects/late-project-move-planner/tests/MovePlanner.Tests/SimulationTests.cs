using MovePlanner;

namespace MovePlanner.Tests;

/// Expected weeks were worked out on paper; the sums stand next to each case.
public class SimulationTests
{
    internal static Project Proj(string id, double work, int due, bool hard = false, double cost = 10, bool licensed = false, bool mayStop = false, string skill = "C#") =>
        new(id, "North", skill, work, due, hard, cost, licensed, mayStop);

    internal static Person Dev(string id, string on, string[]? knows = null, int? ends = null, bool licence = false, bool locked = false, string skill = "C#") =>
        new(id, [skill], licence ? ["North"] : [], on, [.. knows ?? []], ends, locked);

    internal static Portfolio Of(Project[] projects, Person[] people, Rules? rules = null) => new([.. projects], [.. people], rules ?? new Rules());

    static int? Finish(Portfolio p, string id, params Move[] moves) =>
        new Simulation(p).Run(moves).Landings.Single(l => l.Project == id).Finish;

    [Theory]
    [InlineData(10, 5)]
    [InlineData(10.5, 6)]
    public void Two_people_finish_two_person_weeks_a_week(double work, int week) =>
        Assert.Equal(week, Finish(Of([Proj("A", work, 5)], [Dev("a", "A"), Dev("b", "A")]), "A"));

    [Fact]
    public void A_newcomer_late_in_the_project_makes_it_later()
    {
        // Alone: 2 a week, 12 done in week 6. With c: 2, then 1.5 for weeks 2 to 5 = 8, then 3 = 11, then 14 in week 7.
        var p = Of([Proj("A", 12, 6), Proj("B", 5, 50)], [Dev("a", "A"), Dev("b", "A"), Dev("c", "B"), Dev("d", "B")]);
        Assert.Equal(6, Finish(p, "A"));
        Assert.Equal(7, Finish(p, "A", new Move("c", "A")));
    }

    [Fact]
    public void Someone_who_knows_the_code_makes_it_earlier()
    {
        // 2, 1.5, 3, 3, 3 = 12.5 in week 5.
        var p = Of([Proj("A", 12, 6), Proj("B", 5, 50)], [Dev("a", "A"), Dev("b", "A"), Dev("c", "B", ["A"]), Dev("d", "B")]);
        Assert.Equal(5, Finish(p, "A", new Move("c", "A")));
    }

    [Fact]
    public void Waiting_for_a_licence_keeps_the_person_on_the_old_project()
    {
        // c joins A in week 9: 16, 17.5, 20.5 in week 10, no better than 20 in week 10 without c.
        // B has c for weeks 1 to 8 = 16 of 16, so B does not slip at all.
        var p = Of([Proj("A", 20, 6, licensed: true), Proj("B", 16, 8)], [Dev("a", "A", licence: true), Dev("b", "A", licence: true), Dev("c", "B", ["A"]), Dev("d", "B")]);
        var o = new Simulation(p).Run([new Move("c", "A")]);
        Assert.Equal(10, o.Landings[0].Finish);
        Assert.Equal(8, o.Landings[1].Finish);
        Assert.Equal(9, o.Details[0].Joins);
        Assert.True(o.Details[0].WaitsForLicence);
        Assert.Equal(10, o.Details[0].Productive);
    }

    [Fact]
    public void A_person_whose_licence_or_contract_comes_too_late_never_arrives()
    {
        // A is done in week 4 or 10, c could join in week 9.
        Portfolio Case(double work, int? ends) => Of([Proj("A", work, 6, licensed: true), Proj("B", 90, 50)],
            [Dev("a", "A", licence: true), Dev("b", "A", licence: true), Dev("c", "B", ends: ends), Dev("d", "B")]);
        bool Arrives(Portfolio p) => new Simulation(p).Run([new Move("c", "A")]).Details[0].Arrives;
        Assert.False(Arrives(Case(8, null)));
        Assert.False(Arrives(Case(20, 6)));
        Assert.True(Arrives(Case(20, null)));
    }

    [Fact]
    public void A_contract_end_takes_the_person_away()
    {
        // 2 a week to week 3 = 6, then 1 a week: 10 in week 7.
        var p = Of([Proj("A", 10, 5)], [Dev("a", "A"), Dev("b", "A", ends: 3)]);
        Assert.Equal(7, Finish(p, "A"));
    }

    [Fact]
    public void A_borrowed_person_returns_and_needs_a_week_to_settle()
    {
        // A: 1, 0.5, 2, 2 = 5.5, done in week 4. B: 2, 1, 1, 1 = 5, week 5 gives 0.5, then 2, 2, 2 = 11.5 in week 8.
        var p = Of([Proj("A", 4, 4), Proj("B", 10, 5)], [Dev("a", "A"), Dev("b", "B"), Dev("c", "B", ["A"])]);
        Assert.Equal(4, Finish(p, "A", new Move("c", "A")));
        Assert.Equal(8, Finish(p, "B", new Move("c", "A")));
        Assert.Equal(5, Finish(p, "B"));
    }

    [Fact]
    public void Learning_takes_twice_as_long_with_nobody_there_to_teach()
    {
        // c joins in week 2 and learns for 8 weeks, then does 1 a week from week 10: 2 done in week 11.
        var p = Of([Proj("A", 2, 4), Proj("B", 90, 50)], [Dev("c", "B"), Dev("d", "B")]);
        Assert.Null(Finish(p, "A"));
        Assert.Equal(11, Finish(p, "A", new Move("c", "A")));
    }

    [Fact]
    public void Cost_and_hard_dates_are_counted()
    {
        // A lands week 5, due 3: 2 weeks at 10. B lands week 10, due 10.
        var p = Of([Proj("A", 5, 3, hard: true), Proj("B", 10, 10)], [Dev("a", "A"), Dev("b", "B")]);
        var o = new Simulation(p).Run([]);
        Assert.Equal((1, 2, 20.0, 0.0), (o.HardMissed, o.HardWeeksLate, o.LateCost, o.MoveCost));
    }

    [Fact]
    public void Work_that_never_finishes_is_costed_to_the_end_of_the_year()
    {
        var p = Of([Proj("A", 60, 50)], [Dev("a", "A")]);
        var l = new Simulation(p).Run([]).Landings[0];
        Assert.Equal((null, 3, 30.0), (l.Finish, l.WeeksLate, l.Cost));
    }

    [Fact]
    public void The_weekly_table_adds_up_to_the_landing()
    {
        var p = Of([Proj("A", 12, 6), Proj("B", 5, 50)], [Dev("a", "A"), Dev("b", "A"), Dev("c", "B"), Dev("d", "B")]);
        var weeks = new Simulation(p).Weeks([new Move("c", "A")], "A");
        Assert.Equal(7, weeks.Count);
        Assert.Equal(new WeekRow(1, 2, 0, 2, 10), weeks[0]);
        Assert.Equal(new WeekRow(2, 2, 1, 1.5, 8.5), weeks[1]);
        Assert.Equal(new WeekRow(6, 3, 0, 3, 1), weeks[5]);
        Assert.Equal(0, weeks[6].Left);
    }
}
