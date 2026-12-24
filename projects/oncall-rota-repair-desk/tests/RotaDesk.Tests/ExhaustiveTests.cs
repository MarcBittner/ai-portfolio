using RotaDesk;
using Xunit;

namespace RotaDesk.Tests;

/// <summary>60 random teams of four: the solver must equal a search of every rota the checker allows.</summary>
public abstract class ExhaustiveTests
{
    protected static void Compare(Goal goal)
    {
        var rng = new Random(7);
        for (var round = 0; round < 60; round++)
        {
            string[] apps = ["X", "Y"];
            var p = new Plan
            {
                Start = new(2027, 3, 8), Weeks = 2, Budget = 1e6,
                Apps = [Make.App("X", 15), Make.App("Y", rng.Next(2) == 0 ? 15 : 60, hours: 1.5)],
                Team = [.. Enumerable.Range(0, 4).Select(i => Make.Person("E" + i, rng.Next(2) == 0 ? Make.Toronto : Make.India,
                    [.. apps.Where(_ => rng.Next(4) > 0)], rng.Next(1, 3), rng.Next(3) == 0 ? "06:00-22:00" : "any") with
                    {
                        MaxNightWeeks = rng.Next(3), LoadBefore = rng.Next(20), StandbyPerWeek = rng.Next(50, 200),
                        SupportHours = 150 + rng.Next(12), OnCallWeekBefore = rng.Next(5) == 0,
                    })],
                Rota = [new(new(), new()), new(new(), new())],
            };
            var s = Solver.Solve(p, goal);
            Assert.True(s.Proven);
            Assert.Equal(Exhaustive(p, goal), Solver.Scorer(p, goal)(s.Rota), 4);
        }
    }

    static double Exhaustive(Plan p, Goal goal)
    {
        string?[] names = [null, .. p.Team.Select(e => e.Name)];
        var pairs = (from a in names from b in names where a == null || a != b select new Pair(a, b)).ToList();
        var weeks = (from d in pairs from n in pairs
                     let used = new[] { d.Primary, d.Secondary, n.Primary, n.Secondary }.Where(x => x != null).ToList()
                     where used.Distinct().Count() == used.Count select new RotaWeek(d, n)).ToList();
        string[] soft = ["EMPTY", "NOBODY", "RESPONSE"];
        var alone = weeks.Where(w => Allowed([w, new(new(), new())])).ToList();
        var second = weeks.Where(w => Allowed([new(new(), new()), w])).ToList();
        var scorer = Solver.Scorer(p, goal);
        var best = double.MaxValue;
        foreach (var a in alone)
            foreach (var b in second)
            {
                var score = scorer([a, b]);
                if (score < best - 1e-7 && Allowed([a, b])) best = score;
            }
        return best;
        bool Allowed(List<RotaWeek> r) => Checker.Check(p with { Rota = r }).Findings.All(f => soft.Contains(f.Code));
    }
}

// xUnit runs classes side by side, so each goal has its own.
public class LeastChangeIsExact : ExhaustiveTests { [Fact] public void On_random_teams() => Compare(Goal.LeastChange); }
public class FairestIsExact : ExhaustiveTests { [Fact] public void On_random_teams() => Compare(Goal.Fairest); }
public class CheapestIsExact : ExhaustiveTests { [Fact] public void On_random_teams() => Compare(Goal.Cheapest); }
