namespace PremiumDesk;

public sealed record QuoteRequest(string Vehicle, int Miles, bool Educator, DateOnly Start);

public sealed record QuoteResult(
    decimal Annual, decimal MileageFactor, decimal[] Payments, decimal PaymentTotal, DateOnly Renews);

public static class Quote
{
    public static readonly IReadOnlyDictionary<string, decimal> BasePremium = new Dictionary<string, decimal>
    {
        ["sedan"] = 720m,
        ["suv"] = 860m,
        ["truck"] = 910m,
    };

    public const decimal EducatorFactor = 0.92m;

    public static QuoteResult Price(QuoteRequest r, IReadOnlySet<string> patched, Action<string> log)
    {
        Variant For(string ticket) => patched.Contains(ticket) ? Variant.Design : Variant.Shipped;

        var factor = Rules.Mileage(For("mileage"), r.Miles);
        var annual = Math.Round(BasePremium[r.Vehicle] * factor * (r.Educator ? EducatorFactor : 1m), 2);
        log($"INFO  rating vehicle={r.Vehicle} miles={r.Miles} mileageFactor={factor:0.00} annual={annual:0.00}");

        var payments = Rules.Payments(For("payments"), annual);
        var total = payments.Sum();
        if (total != annual)
            log($"WARN  billing scheduleTotal={total:0.00} differs from annual={annual:0.00}");

        var renews = Rules.Renewal(For("renewal"), r.Start);
        log($"INFO  policy start={r.Start:yyyy-MM-dd} renews={renews:yyyy-MM-dd}");
        return new QuoteResult(annual, factor, payments, total, renews);
    }
}
