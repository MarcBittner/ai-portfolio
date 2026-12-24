using OfferDesk.Domain;

namespace OfferDesk;

public sealed record SeedData(IReadOnlyList<Dealer> Dealers, IReadOnlyList<Vehicle> Vehicles, IReadOnlyDictionary<(string, string), OfferSheet> Live);

/// <summary>An invented brand with twelve stores. The sites show what revision 1 allowed; the desk opens on revision 2.</summary>
public static class Seed
{
    public static readonly DateOnly AdDate = new(2026, 12, 28);
    public static readonly string Revision2 = Db.File("revision-2.csv");
    public static readonly string Revision3 = Db.File("revision-3.csv");
    public static readonly SeedData Data = Make();

    static SeedData Make()
    {
        Dealer[] dealers =
        [
            new("harbor-point", "Harbor Point Averic", "Tacoma, WA", "West"), new("mesa-verde", "Mesa Verde Averic", "Tempe, AZ", "West"),
            new("silver-creek", "Silver Creek Averic", "Reno, NV", "West"), new("orchard-row", "Orchard Row Averic", "Fresno, CA", "West"),
            new("cedar-flats", "Cedar Flats Averic", "Wichita, KS", "Central"), new("millbrook", "Millbrook Averic", "Des Moines, IA", "Central"),
            new("prairie-gate", "Prairie Gate Averic", "Omaha, NE", "Central"), new("lakeshore", "Lakeshore Averic", "Duluth, MN", "Central"),
            new("stonebridge", "Stonebridge Averic", "Albany, NY", "East"), new("fairhaven", "Fairhaven Averic", "Norfolk, VA", "East"),
            new("old-mill", "Old Mill Averic", "Scranton, PA", "East"), new("bayview", "Bayview Averic", "Mobile, AL", "East"),
        ];
        (string Model, string Trim, int Msrp)[] line =
        [
            ("Tarn", "Core", 31900), ("Tarn", "Trail", 36400), ("Tarn", "Summit", 42800), ("Drover", "Work", 38200), ("Drover", "Crew", 46500),
            ("Drover", "Summit", 58900), ("Sabine", "Core", 26800), ("Sabine", "Touring", 31300), ("Kite", "Range", 44200), ("Kite", "Long Range", 49900),
        ];
        var before = BulletinFile.Parse(Db.File("revision-1.csv")).Bulletin!;
        var cars = new List<Vehicle>();
        var live = new Dictionary<(string, string), OfferSheet>();
        uint state = 20261228;
        int Next(int below) { state = state * 1664525 + 1013904223; return (int)((state >> 16) % (uint)below); }
        for (var d = 0; d < dealers.Length; d++)
        {
            for (var n = 0; n < 20; n++)
            {
                var (model, trim, msrp) = line[(n + d) % line.Length];
                var year = n % 3 == 2 ? 2027 : 2026;
                var sticker = msrp + Next(12) * 95;
                var price = Math.Round(sticker * (100 - Next(8) * 0.5m) / 100);
                var body = $"7ZA{model[0]}{trim[0]}{d % 10}{n % 10}10{(year == 2026 ? 'T' : 'V')}A{300000 + d * 1000 + n * 37}";
                var vin = body[..8] + Vin.CheckDigit(body) + body[9..];
                var car = new Vehicle(dealers[d].Id, $"{dealers[d].Id[0]}{d + 10}{n:00}".ToUpperInvariant(), vin, year, model, trim, sticker, price);
                cars.Add(car);
                live[(car.DealerId, car.Stock)] = Pricing.Evaluate(car, dealers[d].Region, before, AdDate).Sheet;
            }
        }

        // What went wrong in the dealers' feeds since the last publish.
        int At(string dealer, int n) => cars.FindIndex(c => c.DealerId == dealer) + n;
        void Change(int i, Func<Vehicle, Vehicle> change) => cars[i] = change(cars[i]);
        Change(At("harbor-point", 5), c => c with { Price = Math.Round(c.Msrp * 0.90m) });
        Change(At("fairhaven", 4), c => c with { Msrp = 0 });
        Change(At("silver-creek", 7), c => c with { Vin = c.Vin[..15] + c.Vin[16] + c.Vin[15] });
        var traded = cars[At("millbrook", 3)];
        Change(At("stonebridge", 10), c => traded with { DealerId = c.DealerId, Stock = c.Stock });
        Change(At("prairie-gate", 6), c => c with { Gone = true });
        Change(At("bayview", 11), c => c with { Gone = true });
        foreach (var i in new[] { At("old-mill", 19), At("orchard-row", 18), At("stonebridge", 10) }) live.Remove((cars[i].DealerId, cars[i].Stock));
        return new(dealers, cars, live);
    }
}
