using Legacy;

namespace Cutover.Api;

public static class RecordedOrders
{
    private static readonly decimal[] Prices = [4.20m, 12.95m, 0.85m, 33.10m, 7.45m, 2.30m, 18.00m, 5.55m];
    private static readonly decimal[] Weights = [2.0m, 5.6m, 7.5m, 10.4m, 10.5m, 10.8m, 24.0m, 25.7m, 40.0m];
    private static readonly string[] Codes = ["RET-104", "GOV-220", "WHS-318", "ret-441", "gov-507", "WHS-612", "Gov-733"];

    public static readonly IReadOnlyList<(int Id, Order Order)> All =
        Enumerable.Range(0, 120).Select(i => (5001 + i, new Order(
            1 + i * 7 % 131, Prices[i % Prices.Length], Weights[i * 2 % Weights.Length], Codes[i * 3 % Codes.Length]))).ToList();
}

public record Row(int Id, Order Order, Price Legacy, Price Ported, string[] Rules);
public record ParityReport(int Orders, int Differing, decimal Delta, Dictionary<string, int> ByRule, IReadOnlyList<Row> Rows);
public record RunParityQuery(Fixes Fixes) : IQuery<ParityReport>;

public sealed class ParityHandler(IQueryHandler<PriceOrderQuery, Price> price) : IQueryHandler<RunParityQuery, ParityReport>
{
    public static Price Legacy(Order o)
    {
        var p = new OrderService().PriceOrder(o.Quantity, o.UnitPrice, o.WeightKg, o.CustomerCode);
        return new Price(p.Net, p.Tax, p.Shipping, p.Total);
    }

    public Row Compare(int id, Order order, Fixes fixes)
    {
        var legacy = Legacy(order);
        var ported = price.Handle(new PriceOrderQuery(order, fixes));
        var rules = new List<string>();
        if (legacy.Net != ported.Net) rules.Add("rounding");
        // A tax difference that only follows from the net is the rounding rule's, not the code match's.
        if ((legacy.Tax == 0) != (ported.Tax == 0)) rules.Add("codes");
        else if (legacy.Tax != ported.Tax && legacy.Net == ported.Net) rules.Add("rounding");
        if (legacy.Shipping != ported.Shipping) rules.Add("weight");
        return new Row(id, order, legacy, ported, [.. rules]);
    }

    public ParityReport Handle(RunParityQuery query)
    {
        var rows = RecordedOrders.All.Select(x => Compare(x.Id, x.Order, query.Fixes)).Where(r => r.Rules.Length > 0).ToList();
        var byRule = new[] { "rounding", "codes", "weight" }.ToDictionary(k => k, k => rows.Count(r => r.Rules.Contains(k)));
        return new ParityReport(RecordedOrders.All.Count, rows.Count, rows.Sum(r => r.Ported.Total - r.Legacy.Total), byRule, rows);
    }
}

public record ApproveReleaseCommand(string Stage, Fixes Fixes, string Approver) : ICommand<ReleaseDecision>;
public record ReleaseDecision(bool Approved, string Stage, string Approver, int Differing, string Message);

public sealed class ApproveReleaseHandler(IQueryHandler<RunParityQuery, ParityReport> parity)
    : ICommandHandler<ApproveReleaseCommand, ReleaseDecision>
{
    public static readonly string[] Stages = ["UAT", "Pre-production", "Production"];

    public ReleaseDecision Handle(ApproveReleaseCommand c)
    {
        var differing = parity.Handle(new RunParityQuery(c.Fixes)).Differing;
        // UAT is where differences are looked at, so it opens with them; the later stages do not.
        var approved = differing == 0 || c.Stage == "UAT";
        var message = !approved ? $"Refused: {differing} recorded orders still price differently from the legacy service."
            : differing == 0 ? $"Approved for {c.Stage}: every recorded order prices the same as before."
            : $"Approved for UAT only: testers will see {differing} orders that price differently.";
        return new ReleaseDecision(approved, c.Stage, c.Approver, differing, message);
    }
}
