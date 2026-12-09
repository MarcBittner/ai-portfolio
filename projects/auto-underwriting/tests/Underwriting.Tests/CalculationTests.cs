namespace Underwriting.Tests;

public class CalculationTests
{
    [Theory]
    [InlineData(1_800_000, 899, 60, 37357)]
    [InlineData(1_000_000, 1200, 12, 88849)]
    [InlineData(100_000, 0, 3, 33334)]
    public void Payment_is_amortised_and_rounded_up_to_the_cent(long principal, int aprBps, int months, long expected) =>
        Assert.Equal(expected, Calculations.MonthlyPaymentCents(principal, aprBps, months));

    [Fact]
    public void Extreme_terms_and_rates_do_not_overflow() =>
        Assert.True(Calculations.MonthlyPaymentCents(100_000_000_000, 10_000, Calculations.MaxTermMonths) > 0);

    [Theory]
    [InlineData(0, 899, 60)]
    [InlineData(100, 899, 0)]
    [InlineData(100, -1, 12)]
    public void Nonsense_loan_terms_are_refused(long principal, int aprBps, int months) =>
        Assert.Throws<ArgumentOutOfRangeException>(() => Calculations.MonthlyPaymentCents(principal, aprBps, months));

    [Fact]
    public void Ratios_round_half_up_at_four_places()
    {
        Assert.Equal(0.4301m, Calculations.Ratio(43005, 100000));
        Assert.Equal(0.4300m, Calculations.Ratio(43004, 100000));
        Assert.Null(Calculations.Ratio(1, 0));
    }
}
