namespace Licence.Api;

public record Row(Sale Sale, Charge Legacy, Charge Next, string[] Causes);
public record Product(string Name, int Sales, int Differing, decimal Over, decimal Under);
public record Report(int Sales, int Differing, decimal Over, decimal Under, Product[] Products, Dictionary<string, int> ByCause, Row[] Rows);

public static class Parity
{
    static readonly (string Cause, Func<Fixes, Fixes> Apply)[] Causes =
    [
        ("age", f => f with { Age = true }),
        ("residency", f => f with { Residency = true }),
        ("waived", f => f with { Waived = true }),
        ("length", f => f with { Length = true }),
    ];

    public static Row Compare(Sale sale, Fixes fixes)
    {
        var legacy = LegacyFees.Price(sale);
        var next = NewFees.Price(sale, fixes);
        // a cause is named when fixing it alone changes this answer
        var causes = legacy == next ? [] : Causes.Where(c => NewFees.Price(sale, c.Apply(fixes)) != next).Select(c => c.Cause).ToArray();
        return new Row(sale, legacy, next, causes);
    }

    public static Report Run(Fixes fixes)
    {
        var rows = Sales.All.Select(s => Compare(s, fixes)).ToArray();
        var differing = rows.Where(r => r.Legacy != r.Next).ToArray();
        static decimal Over(IEnumerable<Row> r) => r.Sum(x => Math.Max(0, x.Next.Total - x.Legacy.Total));
        static decimal Under(IEnumerable<Row> r) => r.Sum(x => Math.Max(0, x.Legacy.Total - x.Next.Total));
        var products = Sales.Products.Select(p =>
        {
            var mine = differing.Where(r => r.Sale.Product == p).ToArray();
            return new Product(p, rows.Count(r => r.Sale.Product == p), mine.Length, Over(mine), Under(mine));
        }).ToArray();
        var byCause = Causes.ToDictionary(c => c.Cause, c => differing.Count(r => r.Causes.Contains(c.Cause)));
        return new Report(rows.Length, differing.Length, Over(differing), Under(differing), products, byCause, differing);
    }
}
