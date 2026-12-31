namespace Licence.Api;

public record Sale(int Id, string Product, DateOnly Born, DateOnly ResidentSince, DateOnly SoldOn, int BoatFeet, bool Veteran, bool Agent);
public record Charge(decimal Fee, decimal AgentFee)
{
    public decimal Total => Fee + AgentFee;
}
public record Fixes(bool Age, bool Residency, bool Waived, bool Length);

public static class Sales
{
    public static readonly string[] Products = ["fishing", "hunting", "boat"];
    public static readonly DateOnly SeasonStart = new(2026, 3, 1);

    public static readonly IReadOnlyList<Sale> All = Make();

    static List<Sale> Make()
    {
        var random = new Random(4211);
        var sales = new List<Sale>();
        for (var id = 1; id <= 240; id++)
        {
            var product = Products[id % 3];
            var sold = SeasonStart.AddDays(random.Next(5, 200));
            var born = sold.AddYears(-random.Next(12, 80)).AddDays(-random.Next(0, 365));
            var since = sold.AddDays(-random.Next(20, 3000));
            // the boundary cases a season really brings
            if (id % 11 == 0) born = sold.AddYears(-65).AddDays(-3);
            if (id % 13 == 0) since = sold.AddDays(-180);
            var feet = product == "boat" ? (id % 5 == 0 ? 16 : random.Next(10, 30)) : 0;
            sales.Add(new Sale(id, product, born, since, sold, feet, id % 17 == 0, id % 4 == 0));
        }
        return sales;
    }
}
