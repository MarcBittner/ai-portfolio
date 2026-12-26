using Clinic.Refills;
using Xunit;

public class RefillPolicyTests
{
    static RefillRequest Good() => new(
        Plan: Plan.Active, Supply: Supply.Days30, DaysOnHand: 3,
        DaysSinceVisit: 60, LabAgeDays: 40, Hematocrit: 45m);

    [Fact]
    public void Ordinary_refill_ships() =>
        Assert.Equal(Outcome.Ship, RefillPolicy.Decide(Good()));

    [Fact]
    public void Ninety_day_order_with_fresh_lab_ships() =>
        Assert.Equal(Outcome.Ship, RefillPolicy.Decide(Good() with { Supply = Supply.Days90 }));

    [Fact]
    public void Ninety_day_order_with_old_lab_waits() =>
        Assert.Equal(Outcome.HoldForLab, RefillPolicy.Decide(Good() with { Supply = Supply.Days90, LabAgeDays = 120 }));

    [Fact]
    public void Paused_member_is_stopped() =>
        Assert.Equal(Outcome.Stop, RefillPolicy.Decide(Good() with { Plan = Plan.Paused }));

    [Fact]
    public void High_hematocrit_is_stopped() =>
        Assert.Equal(Outcome.Stop, RefillPolicy.Decide(Good() with { Hematocrit = 56m }));

    [Fact]
    public void Missing_lab_waits() =>
        Assert.Equal(Outcome.HoldForLab, RefillPolicy.Decide(Good() with { LabAgeDays = null }));

    [Fact]
    public void Seven_days_on_hand_is_too_early() =>
        Assert.Equal(Outcome.TooEarly, RefillPolicy.Decide(Good() with { DaysOnHand = 7 }));
}
