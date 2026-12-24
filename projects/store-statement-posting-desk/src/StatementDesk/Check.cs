namespace StatementDesk;

/// <summary>A reader's own export. Everything but the store and its transactions may be left out.</summary>
public record CheckRequest(Store? Store, List<Item>? Items, List<Txn>? Transactions, List<Shift>? Shifts,
    List<Settlement>? Settlements, List<Journal>? Journal, List<Stock>? Stock, List<Txn>? Offline);

public static class Check
{
    public const int MaxCauses = 20;
    const int MaxSales = 500, MaxRows = 3000, MaxLines = 2000, MaxWrongSerials = 100;
    const decimal MaxAmount = 1_000_000_000m;

    public static World ToWorld(CheckRequest? r)
    {
        var errors = new List<string>();
        void Need(bool ok, string text) { if (!ok && errors.Count < 8) errors.Add(text); }
        void Stop() { if (errors.Count > 0) throw new Refused(422, "This export cannot be read.", errors); }
        bool Fine(decimal d) => Math.Abs(d) <= MaxAmount;

        if (r?.Store is not { } s || r.Transactions is not { Count: > 0 })
            throw new Refused(422, "This export cannot be read.", ["It needs a \"store\" object and a \"transactions\" list with at least one sale."]);
        Need(!string.IsNullOrWhiteSpace(s.Id), "store.id is missing");
        Need(!string.IsNullOrWhiteSpace(s.Entity), "store.entity is missing");
        Need(!string.IsNullOrWhiteSpace(s.Currency), "store.currency is missing");
        Need(s.Decimals is >= 0 and <= 3, "store.decimals must be 0 to 3");
        Need(s.TaxRate is >= 0 and <= 1, "store.taxRate must be a fraction such as 0.07");
        Need(s.CashStep is >= 0.001m and <= 1000, "store.cashStep must be 0.001 to 1000, such as 0.01");
        Need(s.DrawerLimit >= 0 && Fine(s.DrawerLimit), "store.drawerLimit must be zero or more");
        Need(r.Transactions.Count <= MaxSales, $"At most {MaxSales} transactions");
        Need(new[] { r.Items?.Count, r.Shifts?.Count, r.Settlements?.Count, r.Journal?.Count, r.Stock?.Count, r.Offline?.Count }.All(n => n is null or <= MaxRows), $"At most {MaxRows} rows in each other list");
        Stop();

        void Sales(string name, List<Txn> list)
        {
            for (var i = 0; i < list.Count; i++)
            {
                var (t, at) = (list[i], $"{name}[{i}]");
                if (t is null) { Need(false, $"{at} is empty"); continue; }
                Need(!string.IsNullOrWhiteSpace(t.Id) && !string.IsNullOrWhiteSpace(t.Receipt), $"{at} needs an id and a receipt");
                Need(t.Store == s.Id, $"{at}.store must be \"{s.Id}\"");
                Need(Fine(t.Total), $"{at}.total is out of range");
                Need(t.Lines is { Count: > 0 and <= 100 } && t.Lines.All(l => l != null && !string.IsNullOrWhiteSpace(l.Item) && Math.Abs((long)l.Qty) <= 10000 && Fine(l.Price) && Fine(l.Discount) && Fine(l.Amount) && Fine(l.Tax)),
                    $"{at}.lines needs 1 to 100 lines, each with an item and sensible amounts");
                Need(t.Payments is { Count: <= 20 } && t.Payments.All(p => p != null && p.Tender is "card" or "cash" && Fine(p.Amount)),
                    $"{at}.payments needs a list with tender \"card\" or \"cash\"");
            }
            Need(list.Where(t => t != null).GroupBy(t => t.Id).All(g => g.Count() == 1), $"{name}: two sales have the same id");
        }
        Sales("transactions", r.Transactions);
        Need(r.Transactions.Concat(r.Offline ?? []).Sum(t => t?.Lines?.Count ?? 0) <= MaxLines, $"At most {MaxLines} sale lines");
        Sales("offline", r.Offline ?? []);
        void Rows<T>(string name, List<T>? list, Func<T, string?> key, Func<T, bool> ok) where T : class
        {
            if (list is null) return;
            Need(list.All(x => x != null && !string.IsNullOrWhiteSpace(key(x)) && ok(x)), $"{name}: a row lacks its key, belongs to another store or is out of range");
            Need(list.Where(x => x != null).GroupBy(key).All(g => g.Count() == 1), $"{name}: a key appears twice");
        }
        Rows("items", r.Items, x => x.Id, x => x.Entities != null && x.Prices != null && x.Name != null && x.Prices.Values.All(p => p >= 0 && Fine(p)) && Fine(x.CostUsd));
        Rows("shifts", r.Shifts, x => x.Id, x => x.Id == $"{s.Id}/{x.Register}" && x.Store == s.Id && x.FirstNo >= 0 && x.LastNo >= x.FirstNo && x.LastNo - x.FirstNo <= 5000 && Fine(x.CashCounted));
        Need(r.Shifts is null || r.Shifts.Count <= 20, "At most 20 shifts");
        Rows("settlements", r.Settlements, x => x.Auth, x => x.Store == s.Id && x.Receipt != null && Fine(x.Amount));
        Rows("journal", r.Journal, x => x.Receipt, x => x.Store == s.Id && Fine(x.Total));
        Rows("stock", r.Stock, x => x.Serial is null ? null : x.Key, x => x.Item != null && x.Store != null && x.Before is 0 or 1 && x.After is 0 or 1);
        Stop();

        var w = new World
        {
            Stores = new() { [s.Id] = s with { UsdRate = s.UsdRate > 0 ? s.UsdRate : 1, Name = string.IsNullOrWhiteSpace(s.Name) ? s.Id : s.Name } },
            Items = (r.Items ?? [.. Sample.Catalog]).ToDictionary(x => x.Id),
            Txns = r.Transactions.ToDictionary(x => x.Id),
            Shifts = (r.Shifts ?? []).ToDictionary(x => x.Id),
            Settlements = (r.Settlements ?? []).ToDictionary(x => x.Auth),
            Journals = (r.Journal ?? []).ToDictionary(x => x.Receipt),
            Stocks = (r.Stock ?? []).ToDictionary(x => x.Key),
            Offline = (r.Offline ?? []).ToDictionary(x => x.Id),
        };
        if (r.Shifts is null) w.Missing.Add("shifts");
        if (r.Settlements is null) w.Missing.Add("settlements");
        if (r.Journal is null) w.Missing.Add("journal");
        if (r.Stock is null) w.Missing.Add("stock");
        var wrong = Rules.Validate(w).Count(i => i.Rule == "SERIAL");
        Need(wrong <= MaxWrongSerials, $"{wrong} serials are not in this stock list. Check that it belongs to store {s.Id}");
        Stop();
        return w;
    }

    /// <summary>A failing sale from the sample day with the evidence around it, as a starting point to edit.</summary>
    public static CheckRequest Example()
    {
        var w = Sample.Create();
        var t = w.Txns[Rules.Validate(w).First(i => i.Store == "MIA").Txn!];
        return new(w.Stores["MIA"], null, [t], null, [.. w.Settlements.Values.Where(x => x.Receipt == t.Receipt)], [w.Journals[t.Receipt]], null, null);
    }
}
