using SyncRunner;

public class RulesTests
{
    private static Row Price(decimal amount, int version = 2) => new("X", "POLO-NVY", "A", amount, version);

    [Theory]
    [InlineData(40, Outcome.Applied)]
    [InlineData(32, Outcome.Applied)]
    [InlineData(31.99, Outcome.Held)]
    [InlineData(0, Outcome.Rejected)]
    public void A_price_change_is_checked_against_the_current_price(decimal amount, Outcome expected) =>
        Assert.Equal(expected, Rules.Decide("price", Price(amount), true, new(40, 1), 20, false).Outcome);

    [Fact]
    public void An_old_version_never_overwrites_a_newer_one() =>
        Assert.Equal(Outcome.Unchanged, Rules.Decide("price", Price(10, 2), true, new(40, 3), 20, true).Outcome);

    [Theory]
    [InlineData(23, 0)]
    [InlineData(24, 0.05)]
    [InlineData(72, 0.10)]
    public void Volume_breaks(int quantity, decimal discount) =>
        Assert.Equal(discount, Rules.VolumeDiscount(quantity));
}
