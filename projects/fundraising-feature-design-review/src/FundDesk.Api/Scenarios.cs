namespace FundDesk.Api;

public record GiftResult(string Title, string Verdict, bool Ok, int Gifts, long TotalCents, List<string> Steps);
public record PledgeResult(long PledgeCents, List<Installment> Installments, long SumCents, bool Ok, string Note);

public static class Scenarios
{
    private static GiftStore Fresh() => new(Path.Combine(Path.GetTempPath(), $"fd-{Guid.NewGuid():N}.db"));

    public static GiftResult Retry(bool protect)
    {
        var s = Fresh();
        var steps = new List<string>();
        for (var i = 1; i <= 3; i++)
        {
            var g = s.Give("Ana Ruiz", 5000, protect ? "web-form-8841" : null);
            steps.Add($"Attempt {i}: gift #{g.Id}{(g.Replayed ? " (same gift returned, nothing new recorded)" : " recorded")}");
        }
        var t = s.Totals();
        var ok = t.Count == 1;
        return new GiftResult(protect ? "Donate button pressed 3 times, with a submission key" : "Donate button pressed 3 times, no key",
            ok ? "Ana is charged once: $50.00." : $"Ana is charged {t.Count} times: ${t.Cents / 100m:F2} for a $50.00 gift.",
            ok, t.Count, t.Cents, steps);
    }

    public static PledgeResult Pledge(long cents, int count)
    {
        var plan = GiftStore.Schedule(cents, count, new DateOnly(2027, 1, 15));
        var sum = plan.Sum(p => p.Cents);
        return new PledgeResult(cents, plan, sum, sum == cents,
            sum == cents ? "Installments add up to the pledge to the cent." : "Installments do not add up.");
    }

    public static GiftResult Rush(int donors)
    {
        var s = Fresh();
        var steps = new List<string>();
        Parallel.For(0, donors, i => s.Give($"Donor {i}", 2500, $"k-{i}"));
        Parallel.For(0, donors, i => s.Give($"Donor {i}", 2500, $"k-{i}"));
        var t = s.Totals();
        steps.Add($"{donors} donors each submit twice at the same moment, concurrently");
        steps.Add($"Recorded: {t.Count} gifts, ${t.Cents / 100m:F2}");
        var ok = t.Count == donors;
        return new GiftResult("Giving-day rush with double submits", ok ? "Every donor counted exactly once." : "Counts are wrong.", ok, t.Count, t.Cents, steps);
    }
}
