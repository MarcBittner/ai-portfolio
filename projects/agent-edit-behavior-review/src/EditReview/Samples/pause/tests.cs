using Clinic.Membership;
using Xunit;

public class PauseRefundTests
{
    [Theory]
    [InlineData(0)]
    [InlineData(2)]
    [InlineData(3)]
    public void Early_pause_gets_the_whole_fee_back(int daysUsed) =>
        Assert.Equal(129m, PauseRefund.For(price: 129m, daysUsed: daysUsed, alreadyPaidOut: false));

    [Fact]
    public void Later_pause_gets_the_unused_part() =>
        Assert.Equal(86m, PauseRefund.For(price: 129m, daysUsed: 10, alreadyPaidOut: false));

    [Fact]
    public void Nothing_is_paid_twice() =>
        Assert.Equal(0m, PauseRefund.For(price: 129m, daysUsed: 10, alreadyPaidOut: true));
}
