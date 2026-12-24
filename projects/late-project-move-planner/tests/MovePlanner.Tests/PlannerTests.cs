using static MovePlanner.Tests.SimulationTests;

namespace MovePlanner.Tests;

public class PlannerTests
{
    static Answer Solve(Portfolio p, Ask? ask = null, int max = 3, List<Move>? own = null, List<Move>? earlier = null) =>
        new Planner(p).Solve(new PlanRequest(p, ask, max, own, earlier));

    // A needs one week less. c knows it, d does not, both sit on B, which has room.
    static Portfolio Small(bool cLocked = false, double workB = 5, bool mayStop = false, double costB = 10) => Of(
        [Proj("A", 12, 5, hard: true), Proj("B", workB, 9, mayStop: mayStop, cost: costB)],
        [Dev("a", "A"), Dev("b", "A"), Dev("c", "B", ["A"], locked: cLocked), Dev("d", "B")]);

    [Fact]
    public void Picks_the_person_who_knows_the_code()
    {
        var r = Solve(Small());
        Assert.Equal("A", r.Focus);
        Assert.Equal((1, 0), (r.Now.HardMissed, r.Best.HardMissed));
        Assert.Equal([new Move("c", "A")], r.Best.Moves);
        Assert.Equal(9, r.PlansTried); // nothing, 4 single moves, and 4 swaps of c or d with a or b; the rest would empty a project
    }

    [Fact]
    public void Says_do_nothing_when_no_allowed_move_helps()
    {
        var r = Solve(Small(cLocked: true));
        Assert.Empty(r.Best.Moves);
        Assert.Contains("not to be moved", r.Candidates.Single(c => c.Person == "c").Blocked);
        Assert.Equal(7, r.Candidates.Single(c => c.Person == "d").Outcome!.Landings[0].Finish);
    }

    [Fact]
    public void A_project_is_emptied_only_when_it_may_stop()
    {
        var one = Of([Proj("A", 12, 5, hard: true), Proj("B", 5, 9)], [Dev("a", "A"), Dev("b", "A"), Dev("c", "B", ["A"])]);
        Assert.Empty(Solve(one).Best.Moves);
        Assert.Contains("nobody who knows it", Solve(one).Candidates.Single().Blocked);
        var stoppable = one with { Projects = [one.Projects[0], one.Projects[1] with { MayStop = true }] };
        Assert.Equal([new Move("c", "A")], Solve(stoppable).Best.Moves);
    }

    [Fact]
    public void A_hard_date_beats_money_and_money_beats_nothing()
    {
        // B slips from week 5 to 8 at 1000 a week, and A's hard date is still kept first.
        var p = Of([Proj("A", 12, 5, hard: true, cost: 1), Proj("B", 10, 5, cost: 1000)],
            [Dev("a", "A"), Dev("b", "A"), Dev("c", "B", ["A"]), Dev("d", "B")]);
        Assert.Equal([new Move("c", "A")], Solve(p).Best.Moves);
        var soft = p with { Projects = [p.Projects[0] with { Hard = false }, p.Projects[1]] };
        Assert.Empty(Solve(soft).Best.Moves);
    }

    [Fact]
    public void A_move_must_be_worth_its_own_cost()
    {
        // c saves A one week worth 10; the move costs 10 or 9.
        var p = Of([Proj("A", 12, 5, cost: 10), Proj("B", 5, 9)], [Dev("a", "A"), Dev("b", "A"), Dev("c", "B", ["A"]), Dev("d", "B")]);
        Assert.Empty(Solve(p).Best.Moves);
        Assert.Single(Solve(p with { Rules = new Rules(MoveCost: 9) }).Best.Moves);
    }

    [Fact]
    public void Granting_the_request_by_head_count_can_make_it_later()
    {
        // B and C both have room; the count takes from the project with most spare weeks, not who knows the code.
        var p = Of([Proj("A", 12, 5, hard: true), Proj("B", 4, 9), Proj("C", 4, 30)],
            [Dev("a", "A"), Dev("b", "A"), Dev("c", "B", ["A"]), Dev("d", "B"), Dev("e", "C"), Dev("f", "C")]);
        var r = Solve(p, new Ask("A", 1));
        Assert.Equal([new Move("e", "A")], r.Asked!.Moves);
        Assert.Equal((6, 7, 5), (r.Now.Landings[0].Finish, r.Asked.Landings[0].Finish, r.Best.Landings[0].Finish));
    }

    [Fact]
    public void Capital_letters_in_a_skill_or_a_known_project_do_not_matter()
    {
        var p = Small();
        p = p with { People = [.. p.People.Select(d => d.Id == "c" ? d with { Skills = ["c#"], Knows = ["a"] } : d)] };
        Assert.Equal([new Move("c", "A")], Solve(p).Best.Moves);
    }

    [Fact]
    public void The_margin_is_the_extra_work_the_date_survives()
    {
        // 2, 1.5, 3, 3, 3 = 12.5 by week 5 against 12.
        Assert.Equal(new Margin("A", 5, 0.5), Solve(Small()).Margins.Single());
    }

    [Fact]
    public void Earlier_advice_is_judged_on_the_new_facts()
    {
        var r = Solve(Small(cLocked: true), earlier: [new Move("c", "A")]);
        Assert.Contains("not to be moved", r.EarlierBlocked);
        Assert.Null(r.Earlier);
        Assert.Equal(0, Solve(Small(), earlier: [new Move("c", "A")]).Earlier!.HardMissed);
    }

    [Fact]
    public void Own_moves_that_break_a_rule_are_refused_with_the_reason()
    {
        var p = Of([Proj("A", 5, 5, skill: "Azure"), Proj("B", 5, 5)], [Dev("a", "A", skill: "Azure"), Dev("b", "B"), Dev("c", "B")]);
        var r = Solve(p, own: [new Move("b", "A")]);
        Assert.Contains("does not have Azure", r.OwnBlocked);
        Assert.Null(r.Own);
        Assert.NotNull(r.Best); // the rest of the page still gets its answer
        Assert.Contains("not on the people list", Solve(p, own: [new Move("nobody", "A")]).OwnBlocked);
    }

    [Fact]
    public void Best_is_never_beaten_by_a_plan_tried_one_by_one()
    {
        var random = new Random(7);
        for (var round = 0; round < 15; round++)
        {
            string[] ids = ["A", "B", "C", "D"];
            var projects = ids.Select(id => Proj(id, random.Next(5, 40), random.Next(3, 15), random.Next(3) == 0, random.Next(1, 60), random.Next(2) == 0, random.Next(4) == 0)).ToArray();
            var people = Enumerable.Range(0, 9).Select(i => Dev($"p{i}", ids[i % 4], [ids[random.Next(4)]], random.Next(4) == 0 ? random.Next(2, 9) : null, random.Next(2) == 0)).ToArray();
            var p = Of(projects, people);
            var planner = new Planner(p);
            var best = planner.Solve(new PlanRequest(p, null)).Best;
            var sim = new Simulation(p);
            foreach (var x in people) foreach (var y in people) foreach (var a in ids) foreach (var b in ids)
            {
                Move[] plan = x == y ? [new(x.Id, a)] : [new(x.Id, a), new(y.Id, b)];
                if (planner.Blocked(plan) is null) Assert.True(Planner.Compare(best, sim.Run(plan)) <= 0);
            }
        }
    }
}
