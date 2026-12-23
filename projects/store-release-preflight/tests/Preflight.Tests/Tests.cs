using Preflight;
using Xunit;

public class Tests
{
    private static Database Fresh() => new(Path.Combine(Path.GetTempPath(), $"pf-{Guid.NewGuid():N}.db"));
    private static Result Of(State s, string id) => Rules.Check(s).Single(r => r.Device.Id == id);

    [Fact]
    public void Versions_compare_as_numbers()
    {
        Assert.True(Rules.AtLeast("3.10", "3.2"));
        Assert.False(Rules.AtLeast("3.1", "3.2"));
    }

    [Fact]
    public void Each_blocker_is_found()
    {
        var s = Seed.Data();
        Assert.Contains(Of(s, "103-REG1").Findings, f => f.Kind == "os-build");
        Assert.Contains(Of(s, "102-REG2").Findings, f => f.Kind == "disk");
        Assert.Contains(Of(s, "104-KDS1").Findings, f => f.Kind == "setting");
        Assert.Contains(Of(s, "101-KDS1").Findings, f => f.Kind == "service");
        Assert.Equal(Verdict.AtRisk, Of(s, "102-REG1").Verdict);
        Assert.Equal(Verdict.Ready, Of(s, "101-REG1").Verdict);
    }

    [Fact]
    public void Upgrading_the_router_and_adding_settings_clears_those_blockers()
    {
        var db = Fresh();
        var before = Rules.Check(db.Load()).Count(r => r.Verdict == Verdict.WillFail);
        Assert.True(db.Upgrade("kitchen-router"));
        Assert.True(db.AddSettings(104));
        Assert.True(db.AddSettings(106));
        var after = Rules.Check(db.Load());
        Assert.True(after.Count(r => r.Verdict == Verdict.WillFail) < before);
        Assert.DoesNotContain(after.SelectMany(r => r.Findings), f => f.Kind is "service" or "setting");
        db.Reset();
        Assert.Equal(before, Rules.Check(db.Load()).Count(r => r.Verdict == Verdict.WillFail));
    }

    [Fact]
    public void Unknown_names_are_refused()
    {
        var db = Fresh();
        Assert.False(db.Upgrade("nope"));
        Assert.False(db.AddSettings(999));
    }

    [Fact]
    public void Plan_never_ships_to_a_failing_device_and_puts_cloud_first()
    {
        var s = Seed.Data();
        var plan = Rules.BuildPlan(s);
        var shipped = plan.Waves.SelectMany(w => w.Devices).ToArray();
        var failing = Rules.Check(s).Where(r => r.Verdict == Verdict.WillFail).Select(r => r.Device.Id);
        Assert.Empty(shipped.Intersect(failing));
        Assert.Contains("kitchen-router 3.2", Assert.Single(plan.CloudFirst));
        Assert.StartsWith("Pilot", plan.Waves[0].Name);
        Assert.Contains("## 4. Roll back if", plan.Runbook);
    }

    [Fact]
    public void Diagnosis_follows_the_state()
    {
        var db = Fresh();
        State s = db.Load();
        Diagnosis Run(string id) => Diagnoser.Run(s, s.Tickets.Single(t => t.Id == id));
        Assert.Contains("still 3.1", Run("T-311").Cause);
        Assert.Contains("disk", Run("T-312").Cause);
        Assert.Contains("does not have it", Run("T-313").Cause);
        db.Upgrade("kitchen-router");
        db.AddSettings(106);
        s = db.Load();
        Assert.Contains("since been upgraded", Run("T-311").Cause);
        Assert.Contains("now in place", Run("T-313").Cause);
    }
}
