namespace StatementDesk;

/// <summary>An invented Saturday in ten invented stores. Every sale is written correctly first, then the upload is damaged.</summary>
public static class Sample
{
    public const string Day = "Saturday 14 November 2026";
    public const string DayCode = "1114";

    static readonly string[] Everywhere = ["US", "CA", "EU", "CH", "JP", "KR", "SG"];

    static readonly Dictionary<string, decimal> Rates = new()
    {
        ["USD"] = 1m, ["CAD"] = 0.72m, ["EUR"] = 1.08m, ["CHF"] = 1.12m, ["JPY"] = 0.0066m, ["KRW"] = 0.00072m, ["SGD"] = 0.75m,
    };

    static Item Make(string id, string name, decimal usd, bool serial, bool service = false, string[]? entities = null) =>
        new(id, name, serial, service, Math.Round(usd * 0.3m), Rates.ToDictionary(r => r.Key, r => Price(usd, r.Key)), entities ?? Everywhere);

    static decimal Price(decimal usd, string currency)
    {
        var step = currency switch { "JPY" => 1000m, "KRW" => 10000m, "CAD" => 1m, _ => 5m };
        return Math.Max(step, Math.Round(usd / Rates[currency] / step) * step);
    }

    public static readonly Item[] Catalog =
    [
        Make("SIGNET", "Anchor signet ring", 640, true),
        Make("CHAIN50", "Rope chain 50 cm", 1450, true),
        Make("CUFF", "Harbor cuff", 2100, true),
        Make("THISTLE", "Thistle pendant", 890, true),
        Make("MOTH", "Moth ring", 1180, true, entities: ["US", "CA", "CH", "JP", "KR", "SG"]),
        Make("WALLET", "Field wallet", 720, false),
        Make("PARFUM", "Cedar eau de parfum 50 ml", 285, false),
        Make("THROW", "Wool throw", 1350, false),
        Make("SNEAKER", "Canvas low sneaker", 795, false),
        Make("ENGRAVE", "Engraving", 85, false, service: true),
        Make("MISC", "Miscellaneous", 0.01m, false),
    ];

    static readonly Store[] StoreList =
    [
        new("BOS", "Boston", "US", "USD", 2, 1m, false, 0.0625m, 0.01m, 10m),
        new("CHI", "Chicago", "US", "USD", 2, 1m, false, 0.1025m, 0.01m, 10m),
        new("MIA", "Miami", "US", "USD", 2, 1m, false, 0.07m, 0.01m, 10m),
        new("MIL", "Milan", "EU", "EUR", 2, 1.08m, true, 0.22m, 0.01m, 10m),
        new("OSA", "Osaka", "JP", "JPY", 0, 0.0066m, true, 0.10m, 1m, 1500m),
        new("PAR", "Paris", "EU", "EUR", 2, 1.08m, true, 0.20m, 0.01m, 10m),
        new("SEO", "Seoul", "KR", "KRW", 0, 0.00072m, true, 0.10m, 10m, 14000m),
        new("SIN", "Singapore", "SG", "SGD", 2, 0.75m, true, 0.09m, 0.05m, 13m),
        new("TOR", "Toronto", "CA", "CAD", 2, 0.72m, false, 0.13m, 0.01m, 13m),
        new("ZRH", "Zurich", "CH", "CHF", 2, 1.12m, true, 0.081m, 0.05m, 10m),
    ];

    sealed class Builder
    {
        public readonly World W = new();
        readonly Random random = new(1114); // a seeded Random keeps its algorithm across .NET versions
        int serial = 31000, auth = 502100;

        public Line Line(Store s, string id, decimal discountRate = 0, string? useSerial = null, int qty = 1)
        {
            var item = W.Items[id];
            var price = item.Prices[s.Currency];
            var discount = s.Round(price * discountRate) * qty;
            var amount = qty * price - discount;
            var no = useSerial ?? (item.Serial ? $"SR-{++serial}" : null);
            if (no != null) W.Stocks[$"{no}@{s.Id}"] = new(no, id, s.Id, qty > 0 ? 1 : 0, qty > 0 ? 0 : 1);
            return new(id, no, qty, price, discount, amount, s.TaxOn(amount));
        }

        public Txn Sale(Store s, int register, int no, int minute, string pay, params Line[] lines)
        {
            var id = $"{s.Id}-{register}-{no}";
            var draft = new Txn(id, s.Id, register, no, $"{s.Id}{register}-{no}", $"{10 + minute / 60:00}:{minute % 60:00}", lines, [], 0);
            var total = Rules.LineSum(s, draft);
            Payment Card(decimal amount) => new("card", amount, $"A{++auth}");
            var half = s.Round(total * 0.6m);
            Payment[] payments = pay switch
            {
                "cash" => [new("cash", Rules.RoundCash(total, Diagnosis.CoinStep.GetValueOrDefault(s.Currency, 0.01m)), null)],
                "split" => [Card(half), Card(total - half)],
                _ => [Card(total)],
            };
            var t = draft with { Total = total, Payments = payments };
            W.Txns[id] = t;
            W.Journals[t.Receipt] = new(t.Receipt, s.Id, total);
            foreach (var p in payments.Where(p => p.Auth != null)) W.Settlements[p.Auth!] = new(p.Auth!, s.Id, t.Receipt, p.Amount);
            return t;
        }

        public void Store(Store s, Func<int, int, (string Pay, Line[] Lines)?> planned)
        {
            string[] goods = ["SIGNET", "CHAIN50", "CUFF", "THISTLE", "WALLET", "PARFUM", "THROW", "SNEAKER"];
            foreach (var register in new[] { 1, 2 })
            {
                var count = 11 + random.Next(5);
                var first = 1000 * register + 100 + random.Next(80);
                for (var i = 0; i < count; i++)
                {
                    var minute = 12 + i * 560 / count + random.Next(20);
                    var roll = random.Next(100);
                    var pay = roll < 72 ? "card" : roll < 90 ? "cash" : "split";
                    if (planned(register, i) is { } plan)
                    {
                        Sale(s, register, first + i, minute, plan.Pay, plan.Lines);
                        continue;
                    }
                    if (i == count - 2 && register == 1)
                    {
                        Sale(s, register, first + i, minute, "card", Line(s, "THISTLE", qty: -1));
                        continue;
                    }
                    var lines = new List<Line> { Line(s, goods[random.Next(goods.Length)], random.Next(6) == 0 ? 0.125m : 0) };
                    if (random.Next(4) == 0) lines.Add(Line(s, goods[4 + random.Next(4)]));
                    if (lines[0].Serial != null && random.Next(4) == 0) lines.Add(Line(s, "ENGRAVE"));
                    Sale(s, register, first + i, minute, pay, [.. lines]);
                }
                var cash = W.Live(s.Id).Where(t => t.Register == register).Sum(t => t.Of("cash"));
                W.Shifts[$"{s.Id}/{register}"] = new($"{s.Id}/{register}", s.Id, register, "2.4.0", first, first + count - 1, cash);
            }
            foreach (var id in new[] { "SIGNET", "CUFF" })
            {
                var no = $"SR-{++serial}";
                W.Stocks[$"{no}@{s.Id}"] = new(no, id, s.Id, 1, 1);
            }
        }

        public void Edit(string store, int register, int position, Func<Txn, Txn> edit)
        {
            var t = At(store, register, position);
            W.Txns[t.Id] = edit(t);
        }

        public Txn At(string store, int register, int position) =>
            W.Txns[$"{store}-{register}-{W.Shifts[$"{store}/{register}"].FirstNo + position}"];

        public void Counted(string shift, decimal difference) =>
            W.Shifts[shift] = W.Shifts[shift] with { CashCounted = W.Shifts[shift].CashCounted + difference };
    }

    public static World Create()
    {
        var b = new Builder();
        foreach (var i in Catalog) b.W.Items[i.Id] = i;
        foreach (var s in StoreList) b.W.Stores[s.Id] = s;
        foreach (var s in StoreList)
            b.Store(s, (register, i) => (s.Id, register, i) switch
            {
                ("PAR", 1, 1 or 4 or 6 or 8) => ("card", [b.Line(s, i % 4 == 0 ? "SIGNET" : "CHAIN50"), b.Line(s, "ENGRAVE")]),
                ("PAR", 1, _) => ("card", [b.Line(s, i % 2 == 0 ? "PARFUM" : "WALLET")]),
                ("PAR", 2, 3) => ("card", [b.Line(s, "MOTH")]),
                ("MIL", 1, 2 or 5) or ("MIL", 2, 4) => ("card", [b.Line(s, "MOTH")]),
                ("MIA", 1, 3) => ("split", [b.Line(s, "CUFF"), b.Line(s, "CHAIN50")]),
                ("MIA", 2, 6) => ("split", [b.Line(s, "THROW"), b.Line(s, "SIGNET")]),
                ("CHI", 2, 5) => ("card", [b.Line(s, "CHAIN50")]),
                ("CHI", 2, 6) => ("cash", [b.Line(s, "PARFUM")]),
                ("OSA", 2, 7) => ("card", [b.Line(s, "CUFF")]),
                ("OSA", 2, 8) => ("cash", [b.Line(s, "PARFUM")]),
                ("OSA", 2, 9) => ("card", [b.Line(s, "WALLET")]),
                ("SEO", 1, 4) => ("card", [b.Line(s, "SIGNET", useSerial: "SR-20481")]),
                ("TOR", _, 1 or 5 or 8) => ("cash", [b.Line(s, i == 5 ? "WALLET" : "PARFUM", i == 1 ? 0.125m : 0)]),
                _ => null,
            });

        var w = b.W;
        b.Counted("BOS/1", -3m);
        b.Counted("ZRH/2", 0.5m);
        b.Counted("SEO/2", -1000m);

        w.Shifts["PAR/1"] = w.Shifts["PAR/1"] with { PosVersion = "2.4.1" };
        foreach (var i in new[] { 1, 4, 6, 8 })
            b.Edit("PAR", 1, i, t => t with { Lines = [.. t.Lines.Where(l => l.Item != "ENGRAVE")] });

        b.Edit("MIA", 1, 3, t => t with { Payments = [t.Payments[0]] });
        b.Edit("MIA", 2, 6, t => t with { Payments = [t.Payments[0]] });

        foreach (var i in new[] { 5, 6 })
        {
            var t = b.At("CHI", 2, i);
            w.Txns.Remove(t.Id);
            w.Offline[t.Id] = t;
        }

        for (var i = 0; i < 3; i++)
        {
            var t = b.At("OSA", 2, 7 + i);
            w.Txns[$"OSA-2-{9001 + i}"] = t with { Id = $"OSA-2-{9001 + i}", No = 9001 + i };
        }

        b.Edit("SEO", 1, 4, t => t with { Lines = [t.Lines[0] with { Serial = "SR-20418" }] });
        w.Stocks["SR-20418@BOS"] = new("SR-20418", "SIGNET", "BOS", 1, 1);
        w.Stocks["SR-20488@SEO"] = new("SR-20488", "SIGNET", "SEO", 1, 1);
        return w;
    }
}
