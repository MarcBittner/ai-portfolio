using OrderLedger.Api;
using Xunit;

namespace OrderLedger.Tests;

public class OrderMathTests
{
    [Theory]
    [InlineData(0, 0)]
    [InlineData(1, 0)]
    [InlineData(61, 5)]
    [InlineData(199, 16)]
    [InlineData(200, 17)] // exactly 16.5 cents: the half rounds up
    [InlineData(6500, 536)]
    [InlineData(12900, 1064)]
    public void Tax_is_integer_half_up_at_8_25_percent(long subtotal, long tax) => Assert.Equal(tax, OrderMath.Tax(subtotal));

    [Fact]
    public void Journal_always_balances()
    {
        for (long s = 1; s < 5000; s += 37)
        {
            var j = OrderMath.Journal(s, OrderMath.Tax(s));
            Assert.Equal(j.Sum(l => l.DebitCents), j.Sum(l => l.CreditCents));
        }
    }

    [Fact]
    public void External_reference_round_trips() => Assert.Equal(42, OrderMath.OrderIdOf(OrderMath.ExternalRef(42)));
}

public class ReconcilerTests
{
    static readonly DateTimeOffset T = new(2026, 12, 9, 12, 0, 0, TimeSpan.Zero);

    static JournalEntry J(string xref, long debit, long credit) =>
        new("JE-1", xref, T, EntryTypes.Sale, [new("1200", debit, 0), new("4000", 0, credit)]);

    [Fact]
    public void Reports_each_finding_kind()
    {
        var orders = new List<OrderState>
        {
            new(1, 100, "Posted", T), new(2, 200, "Posted", T), new(3, 300, "Posted", T),
            new(4, 400, "DeadLetter", T), new(5, 500, "Pending", T.AddSeconds(-60)), new(6, 600, "Pending", T),
        };
        var journals = new List<JournalEntry> { J("ORD-1", 100, 100), J("ORD-2", 250, 250), J("ORD-99", 70, 70), J("ORD-6", 5, 9) };
        var r = Reconciler.Compute(orders, journals, T, 20);

        Assert.Equal(1, r.Matched);
        var kinds = r.Findings.Select(f => f.Kind).OrderBy(k => k).ToArray();
        Assert.Equal(["AmountMismatch", "Lagging", "MissingInErp", "Orphan", "Stuck", "Unbalanced"], kinds);
    }
}

public class BackoffTests
{
    [Fact]
    public void Backoff_doubles_and_caps()
    {
        var o = new SyncOptions(BackoffBaseSeconds: 2, BackoffCapSeconds: 30);
        Assert.Equal(TimeSpan.FromSeconds(2), OutboxProcessor.Backoff(o, 0));
        Assert.Equal(TimeSpan.FromSeconds(8), OutboxProcessor.Backoff(o, 2));
        Assert.Equal(TimeSpan.FromSeconds(30), OutboxProcessor.Backoff(o, 9));
    }
}
