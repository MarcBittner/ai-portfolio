using FundAllocation;
using Xunit;

public class EngineTests
{
    static readonly FundData Fund = Sample.Data();

    [Fact]
    public void Largest_remainder_shares_add_up_to_the_total()
    {
        var (amounts, _) = Engine.Round([100m / 3, 100m / 3, 100m / 3], exact: true);
        Assert.Equal([33.34m, 33.33m, 33.33m], amounts);
    }

    [Fact]
    public void Every_service_run_reconciles_to_the_cent()
    {
        foreach (var call in Fund.Calls)
            Assert.Equal(0m, Engine.Calculate(Fund, call, Rules.Service).Shortfall);
    }

    [Fact]
    public void Desktop_calculation_is_short_when_an_investor_is_excused()
    {
        var run = Engine.Calculate(Fund, Fund.Calls[1], Rules.Desktop);
        Assert.True(run.Shortfall > 1_000_000m);
    }

    [Fact]
    public void Causes_add_up_to_the_whole_difference()
    {
        var differences = Parity.Compare(Fund);
        Assert.NotEmpty(differences);
        Assert.All(differences, d => Assert.Equal(d.Service - d.Desktop, d.ByCause.Values.Sum()));
        Assert.All(Parity.Causes, c => Assert.Contains(differences, d => d.ByCause.ContainsKey(c.Id)));
    }

    [Fact]
    public void Gate_stays_shut_until_every_cause_is_decided_and_calls_reconcile()
    {
        var decisions = new Dictionary<string, Decision>();
        Assert.False(Parity.Check(Fund, decisions).Open);
        foreach (var c in Parity.Causes) decisions[c.Id] = new(c.Id, true, "agreed with fund accounting");
        Assert.True(Parity.Check(Fund, decisions).Open);
        decisions["excused"] = new("excused", false, "keep what the desktop does");
        Assert.Contains(Parity.Check(Fund, decisions).Blockers, b => b.StartsWith("Q2 2026 call does not reconcile"));
    }

    [Fact]
    public void Keeping_the_quarter_year_fee_still_reconciles()
    {
        var decisions = Parity.Causes.ToDictionary(c => c.Id, c => new Decision(c.Id, c.Id != "days", "per the fund agreement"));
        Assert.True(Parity.Check(Fund, decisions).Open);
    }
}
