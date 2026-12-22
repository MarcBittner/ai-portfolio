namespace UpfitInventory.Api;

public static class Catalog
{
    public static readonly IReadOnlyList<Body> Bodies =
    [
        new("SVC-108", "Service body", "9 ft service body", "Ridgeline Upfit", 1650, 84, 86, 14800, 5),
        new("SVC-132", "Service body", "11 ft service body", "Ridgeline Upfit", 2050, 108, 110, 17900, 6),
        new("DMP-09", "Dump body", "9 ft dump body", "Harbor Body Works", 2300, 60, 84, 16400, 4),
        new("FLT-12", "Flatbed", "12 ft flatbed", "Harbor Body Works", 1400, 84, 108, 9200, 3),
        new("BOX-16", "Box body", "16 ft dry box", "Prairie Truck Equipment", 2900, 108, 120, 19600, 8),
        new("RFR-14", "Refrigerated", "14 ft refrigerated box", "Prairie Truck Equipment", 4100, 108, 120, 38500, 10),
    ];

    public static Body? Body(string? code) => Bodies.FirstOrDefault(b => b.Code == code);

    public static IReadOnlyList<Truck> Seed()
    {
        static Truck T(string stock, string model, string dealer, string city, int gvwr, int curb, int ca, int price,
            string stage = Stages.Bare, string? body = null, int seq = 0) =>
            new(new Chassis(stock, model, dealer, city, gvwr, curb, ca, price), stage, body, seq, null, 1);
        return
        [
            T("NL-4501", "Northline 450 regular cab", "Summit Commercial", "Columbus", 16500, 6900, 84, 58200, Stages.Ready, "SVC-108", 3),
            T("NL-4502", "Northline 450 regular cab", "Summit Commercial", "Columbus", 16500, 6900, 84, 57900),
            T("NL-5508", "Northline 550 regular cab", "Lakeshore Trucks", "Toledo", 19500, 7400, 108, 64300, Stages.AtUpfitter, "SVC-132", 2),
            T("HV-3511", "Halvard 3500 chassis cab", "Lakeshore Trucks", "Toledo", 12300, 6100, 60, 49800, Stages.Ready, "DMP-09", 3),
            T("HV-5514", "Halvard 5500 crew cab", "Summit Commercial", "Dayton", 19500, 8100, 108, 68700),
            T("NL-6520", "Northline 650 regular cab", "Iron Gate Motors", "Indianapolis", 25950, 9800, 120, 79400),
            T("HV-4517", "Halvard 4500 regular cab", "Iron Gate Motors", "Indianapolis", 16500, 7000, 80, 55600),
            T("NL-3525", "Northline 350 regular cab", "Summit Commercial", "Dayton", 11500, 5900, 60, 45100),
        ];
    }
}
