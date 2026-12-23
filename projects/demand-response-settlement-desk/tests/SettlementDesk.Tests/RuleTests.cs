using SettlementDesk;
using Xunit;

public class SettlementRules
{
    static readonly ProgramRule Rule = new("P", "Test", 100, 30, 60, 5, 4, 200m, 100m, 50m);
    static readonly EventWindow Window = new(new DateOnly(2026, 7, 14), 14, 16);
    static readonly HashSet<DateOnly> Events = [new(2026, 7, 14), new(2026, 7, 8)];

    // Baseline days 13, 10, 9, 7, 6 July carry 1000, 1100, 900, 1200, 1100 kW; the 900 day is dropped.
    static List<Reading> Load(decimal eventKw)
    {
        var days = new (int Day, decimal Kw)[] { (14, eventKw), (13, 1000), (10, 1100), (9, 900), (8, 300), (7, 1200), (6, 1100), (3, 800) };
        return days.SelectMany(d => new[] { 14, 15 }.Select(h => new Reading(new DateTime(2026, 7, d.Day, h, 0, 0), d.Kw))).ToList();
    }

    [Fact]
    public void High_four_of_five_baseline_skips_weekends_and_event_days()
    {
        var s = Calculator.Settle(Rule, Window, 500, 70m, Load(600), Events);
        Assert.Equal(1100m, s.Hours[0].BaselineKw);
        Assert.Equal(500m, s.DeliveredKw);
        Assert.Equal(1.000m, s.Mwh);
        Assert.Equal((200m, 50m, 0m, 250m, 175m, 75m),
            (s.EnergyAmount, s.CapacityAmount, s.Penalty, s.Net, s.CustomerAmount, s.RetainedAmount));
    }

    [Fact]
    public void Under_delivery_is_penalised_per_missing_mwh()
    {
        var s = Calculator.Settle(Rule, Window, 500, 70m, Load(800), Events);
        Assert.Equal(60m, s.PerformancePct);
        Assert.Equal(20m, s.Penalty);
        Assert.Equal(150m, s.Net);
    }

    [Fact]
    public void Leaving_an_event_day_in_the_baseline_lowers_it()
    {
        var s = Calculator.Settle(Rule, Window, 500, 70m, Load(600), Events, keepEventDays: true);
        Assert.Equal(1050m, s.Hours[0].BaselineKw);
    }

    [Fact]
    public void A_missing_reading_holds_the_payment()
    {
        var load = Load(600);
        load.RemoveAll(r => r.StartsAt == new DateTime(2026, 7, 14, 15, 0, 0));
        var s = Calculator.Settle(Rule, Window, 500, 70m, load, Events);
        Assert.Equal("held", s.Status);
        Assert.Equal(["2026-07-14 15:00"], s.Missing);
        Assert.Equal(0m, s.CustomerAmount);
    }

    [Fact]
    public void Enrollment_checks_name_what_blocks_a_site()
    {
        var site = new Site(1, 1, "C", 70, "Gen", "generator", "Z", "M", null, 500, 400, 45, 60, false);
        var failed = Eligibility.Evaluate(site, Rule, 400, 100).Where(c => !c.Passed).Select(c => c.Rule);
        Assert.Equal(["Tested capacity", "Response notice", "Utility account", "Emergency run permit"], failed);
    }

    [Fact]
    public void Meter_file_rejects_bad_lines_with_their_numbers()
    {
        var (rows, rejected) = MeterCsv.Parse(
            "meter_id,starts_at,kw\nM1,2026-07-14 15:00,12.5\nM2,2026-07-14 15:00,1\nM1,2026-07-14 15:30,1\nM1,2026-07-14 16:00,-4\nM1,2026-07-14 15:00,9",
            new HashSet<string> { "M1" });
        Assert.Equal(12.5m, Assert.Single(rows).Kw);
        Assert.Equal(["line 3: unknown meter", "line 4: time must be yyyy-MM-dd HH:00", "line 5: kw must be a number from 0 to 100000",
            "line 6: same meter and hour twice in this file"], rejected);
    }
}
