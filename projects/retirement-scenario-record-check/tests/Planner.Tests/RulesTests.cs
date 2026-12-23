using Planner.Api;
using Xunit;

namespace Planner.Tests;

public class RulesTests
{
    private static DateOnly D(int y, int m = 1, int d = 1) => new(y, m, d);

    private static Employee Person(Plan plan, DateOnly birth, DateOnly start, int sick = 0) =>
        new("1", "t", plan, birth, sick, 2000, [new ServicePeriod(start, null, ServiceKind.Civilian, false, "x")],
            [new Salary(start, 100000)]);

    [Theory]
    [InlineData(1947, 660)]
    [InlineData(1950, 666)]
    [InlineData(1960, 672)]
    [InlineData(1967, 678)]
    [InlineData(1970, 684)]
    public void Minimum_retirement_age_follows_the_birth_year_table(int year, int months) =>
        Assert.Equal(months, Annuity.MinimumRetirementAgeMonths(year));

    [Fact]
    public void Fers_uses_one_point_one_percent_at_62_with_20_years()
    {
        var e = Person(Plan.Fers, D(1964), D(2001));
        var estimate = Annuity.Calculate(e, D(2026, 1, 1).AddDays(-1).AddDays(1), Survivor.None);
        Assert.Equal(300, estimate.ServiceMonths);
        Assert.Equal((int)(100000 * 0.011m * 25 / 12), estimate.Monthly);
        Assert.Equal(0, estimate.SupplementMonthly);
    }

    [Fact]
    public void Fers_reduces_five_percent_a_year_under_62_with_ten_years()
    {
        var e = Person(Plan.Fers, D(1970), D(2012));
        var estimate = Annuity.Calculate(e, D(2027), Survivor.None);
        Assert.True(estimate.Eligible);
        Assert.Equal(25m, estimate.AgeReductionPercent);
        Assert.Equal(0, estimate.SupplementMonthly);
    }

    [Fact]
    public void Fers_pays_a_supplement_before_62_when_unreduced()
    {
        var e = Person(Plan.Fers, D(1970), D(1997));
        var estimate = Annuity.Calculate(e, D(2027), Survivor.None);
        Assert.Equal(0, estimate.AgeReductionPercent);
        Assert.Equal(1500, estimate.SupplementMonthly);
    }

    [Fact]
    public void Full_survivor_election_costs_ten_percent_under_Fers()
    {
        var e = Person(Plan.Fers, D(1964), D(2001));
        var none = Annuity.Calculate(e, D(2026), Survivor.None);
        var full = Annuity.Calculate(e, D(2026), Survivor.Full);
        Assert.Equal(Math.Floor(27500 * 0.9m / 12), full.Monthly);
        Assert.Equal(Math.Floor(27500 * 0.5m / 12), full.SurvivorMonthly);
        Assert.True(full.Monthly < none.Monthly);
    }

    [Fact]
    public void Csrs_is_capped_at_80_percent()
    {
        var e = Person(Plan.Csrs, D(1950), D(1970));
        Assert.Equal((int)(80000m / 12), Annuity.Calculate(e, D(2026), Survivor.None).Monthly);
    }

    [Fact]
    public void Sick_leave_adds_to_the_amount_but_not_to_eligibility()
    {
        var without = Person(Plan.Fers, D(1970), D(1997, 2));
        var with = without with { SickLeaveHours = 2087 };
        Assert.False(Annuity.Eligibility(with, D(2026, 12)).Eligible && Annuity.Eligibility(with, D(2026, 12)).ReductionPercent == 0);
        Assert.Equal(Annuity.Calculate(without, D(2028), Survivor.None).ServiceMonths + 12,
            Annuity.Calculate(with, D(2028), Survivor.None).ServiceMonths);
    }

    [Fact]
    public void High3_takes_the_best_36_months_in_a_row() =>
        Assert.Equal(103333, Annuity.High3([new(D(2000), 90000), new(D(2020), 100000), new(D(2023), 105000)], D(2025)));

    [Fact]
    public void Overlapping_periods_are_counted_once()
    {
        var e = Person(Plan.Fers, D(1970), D(2000)) with
        {
            Service =
            [
                new(D(2000), D(2009, 12, 31), ServiceKind.Civilian, false, "a"),
                new(D(2005), D(2009, 12, 31), ServiceKind.Civilian, false, "b"),
            ],
        };
        Assert.Equal(3600, Annuity.ServiceDays(e, D(2026)));
    }
}
