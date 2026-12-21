using SiteDesk;
using Xunit;

public class CoreTests
{
    static WorkOrder Wo(string id, int p, params string[] deps) =>
        new(id, "A-101", "B", "mechanical", p, id, Seed.SiteNow, deps, Status.Open);

    [Fact]
    public void Legacy_misses_same_day_overdue_and_fix_catches_it()
    {
        var o = Seed.Orders.First(x => x.Id == "WO-1001");
        Assert.False(Overdue.Legacy(o, Seed.SiteNow));
        Assert.True(Overdue.Fixed(o, Seed.SiteNow));
    }

    [Fact]
    public void Done_orders_are_never_overdue() =>
        Assert.False(Overdue.Fixed(Wo("X", 1) with { Status = Status.Done, DueLocal = Seed.SiteNow.AddDays(-3) }, Seed.SiteNow));

    [Fact]
    public void Scheduler_respects_dependencies_before_priority()
    {
        var r = Scheduler.Order(new[] { Wo("B", 1, "A"), Wo("A", 5) }).Select(o => o.Id);
        Assert.Equal(new[] { "A", "B" }, r);
    }

    [Fact]
    public void Scheduler_detects_cycle() =>
        Assert.Throws<CycleException>(() => Scheduler.Order(new[] { Wo("A", 1, "B"), Wo("B", 1, "A") }));

    [Fact]
    public void Agent_refuses_locked_out_assets()
    {
        var r = new Agent(Seed.Orders, Seed.Assets, Seed.SiteNow).Run("What first in zone B?");
        Assert.Contains(r.Refused, s => s.StartsWith("WO-1003"));
        Assert.DoesNotContain(r.Plan, s => s.Contains("WO-1003"));
        Assert.StartsWith("Start with WO-1001", r.Answer);
    }

    [Fact]
    public void Agent_trade_filter_and_trace()
    {
        var r = new Agent(Seed.Orders, Seed.Assets, Seed.SiteNow).Run("electrical work in zone C");
        Assert.All(r.Plan, s => Assert.Contains("electrical", s));
        Assert.Equal("list_open_orders", r.Trace[0].Tool);
        Assert.Equal("flag_overdue", r.Trace[^1].Tool);
    }
}

public class DependentTests
{
    [Fact]
    public void Dependents_of_locked_out_orders_are_held()
    {
        var orders = new[]
        {
            new WorkOrder("L1", "A-102", "B", "mechanical", 1, "locked", Seed.SiteNow, Array.Empty<string>(), Status.Open),
            new WorkOrder("L2", "A-101", "B", "mechanical", 1, "dependent", Seed.SiteNow, new[] { "L1" }, Status.Open),
        };
        var r = new Agent(orders, Seed.Assets, Seed.SiteNow).Run("zone B");
        Assert.Contains(r.Refused, s => s.StartsWith("L2: waits on L1"));
        Assert.Empty(r.Plan);
    }
}
