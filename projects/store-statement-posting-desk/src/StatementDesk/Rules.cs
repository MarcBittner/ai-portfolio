namespace StatementDesk;

/// <summary>Store transaction validation, and the controls a statement must agree with before it may post.</summary>
public static class Rules
{
    public static decimal LineSum(Store s, Txn t) => t.Lines.Sum(l => l.Amount + (s.PricesIncludeTax ? 0 : l.Tax));

    public static decimal RoundCash(decimal value, decimal step) =>
        Math.Round(value / step, MidpointRounding.AwayFromZero) * step;

    /// <summary>What the payments should add up to when only the cash part may be rounded.</summary>
    public static decimal Due(Txn t, decimal step)
    {
        if (!t.Payments.Any(p => p.Tender == "cash")) return t.Total;
        var other = t.Paid - t.Of("cash");
        return other + RoundCash(t.Total - other, step);
    }

    public static HashSet<string> LaterCopies(World w) => w.Txns.Values.Where(t => t.Excluded is null)
        .GroupBy(t => (t.Store, t.Receipt)).SelectMany(g => g.OrderBy(t => t.No).Skip(1)).Select(t => t.Id).ToHashSet();

    public static List<Issue> Validate(World w)
    {
        var issues = new List<Issue>();
        var copies = LaterCopies(w);
        var sold = new HashSet<string>();
        foreach (var t in w.Txns.Values.Where(t => t.Excluded is null).OrderBy(t => t.Store).ThenBy(t => t.Register).ThenBy(t => t.No))
        {
            var s = w.Stores[t.Store];
            void Add(string rule, decimal gap, string text, string? subject = null) => issues.Add(new(rule, t.Store, t.Id, t.ShiftId, gap, text, subject));
            if (copies.Contains(t.Id))
            {
                Add("COPY", t.Total, $"Receipt {t.Receipt} is already in this statement");
                continue;
            }
            foreach (var l in t.Lines)
            {
                if (!w.Items.TryGetValue(l.Item, out var item) || !item.Entities.Contains(s.Entity))
                    Add("ITEM", l.Amount, $"Item {l.Item} is not released to company {s.Entity}", l.Item);
                if (l.Amount != s.Round(l.Qty * l.Price - l.Discount) || l.Tax != s.TaxOn(l.Amount))
                    Add("LINE", l.Amount - s.Round(l.Qty * l.Price - l.Discount),
                        $"Line {l.Item} does not follow from its quantity, price, discount and tax rate");
                if (l.Serial is null || l.Qty <= 0) continue;
                var known = w.Stocks.TryGetValue($"{l.Serial}@{t.Store}", out var stock) && stock.Before > 0 && stock.Item == l.Item;
                if (w.Has("stock") && !known) Add("SERIAL", l.Amount, $"Serial {l.Serial} was not in stock at {t.Store}", l.Serial);
                else if (!sold.Add($"{l.Serial}@{t.Store}")) Add("SERIAL", l.Amount, $"Serial {l.Serial} is sold twice", l.Serial);
            }
            var sum = LineSum(s, t);
            if (t.Total != sum) Add("TOTAL", t.Total - sum, $"Sale total {s.Money(t.Total)}, lines add up to {s.Money(sum)}");
            var due = Due(t, s.CashStep);
            if (t.Paid != due) Add("PAYMENT", t.Total - t.Paid, $"Sale total {s.Money(t.Total)}, payments add up to {s.Money(t.Paid)}");
        }
        if (w.Has("shifts"))
            foreach (var shift in w.Shifts.Values.OrderBy(x => x.Id))
            {
                var here = w.Live(shift.Store).Where(t => t.Register == shift.Register).Select(t => t.No).ToHashSet();
                var gaps = Enumerable.Range(shift.FirstNo, shift.LastNo - shift.FirstNo + 1)
                    .Where(n => !here.Contains(n) && shift.AcceptedMissing?.Contains(n) != true).ToList();
                if (gaps.Count > 0)
                    issues.Add(new("GAP", shift.Store, null, shift.Id, gaps.Count,
                        $"Register {shift.Register} closed at number {shift.LastNo}, not uploaded: {string.Join(", ", gaps.Take(5))}{(gaps.Count > 5 ? " and more" : "")}"));
            }
        return issues;
    }

    public static List<Control> Controls(World w)
    {
        var list = new List<Control>();
        foreach (var s in w.Stores.Values)
        {
            var live = w.Live(s.Id).ToList();
            void Compare(string kind, IEnumerable<(string Receipt, decimal Amount)> expected, IEnumerable<(string Receipt, decimal Amount)> actual)
            {
                var want = expected.GroupBy(x => x.Receipt).ToDictionary(g => g.Key, g => g.Sum(x => x.Amount));
                var have = actual.GroupBy(x => x.Receipt).ToDictionary(g => g.Key, g => g.Sum(x => x.Amount));
                foreach (var r in want.Keys.Union(have.Keys))
                    list.Add(new($"{kind}:{r}", kind, s.Id, r, want.GetValueOrDefault(r), have.GetValueOrDefault(r), 0));
            }
            if (w.Has("journal"))
                Compare("journal", w.Journals.Values.Where(j => j.Store == s.Id).Select(j => (j.Receipt, j.Total)), live.Select(t => (t.Receipt, t.Total)));
            if (w.Has("settlements"))
                Compare("card", w.Settlements.Values.Where(x => x.Store == s.Id).Select(x => (x.Receipt, x.Amount)), live.Select(t => (t.Receipt, t.Of("card"))));
            if (w.Has("shifts"))
                foreach (var shift in w.Shifts.Values.Where(x => x.Store == s.Id))
                {
                    var mine = live.Where(t => t.Register == shift.Register).ToList();
                    list.Add(new($"cash:{shift.Id}", "cash", s.Id, shift.Id, shift.CashCounted, mine.Sum(t => t.Of("cash")), s.DrawerLimit));
                    list.Add(new($"count:{shift.Id}", "count", s.Id, shift.Id, shift.LastNo - shift.FirstNo + 1, mine.Count, 0));
                }
            if (w.Has("stock"))
            {
                var sold = live.SelectMany(t => t.Lines).Where(l => l.Serial != null)
                    .GroupBy(l => (l.Serial, l.Item)).ToDictionary(g => g.Key, g => g.Sum(l => l.Qty));
                foreach (var x in w.Stocks.Values.Where(x => x.Store == s.Id))
                    list.Add(new($"stock:{x.Key}", "stock", s.Id, x.Serial, x.Before - x.After, sold.GetValueOrDefault((x.Serial, x.Item)), 0));
            }
        }
        return list;
    }

    public static bool Ready(World w, string store) => ReadyStores(w).Contains(store);

    public static HashSet<string> ReadyStores(World w)
    {
        var held = Validate(w).Select(i => i.Store).Concat(Controls(w).Where(c => c.Off).Select(c => c.Store)).ToHashSet();
        return w.Stores.Keys.Where(s => !held.Contains(s)).ToHashSet();
    }

    public static string Describe(World w, Control c)
    {
        var s = w.Stores[c.Store];
        return c.Kind switch
        {
            "journal" when c.Expected == 0 => $"Receipt {c.Scope} was never printed, but {s.Money(c.Actual)} would be booked on it.",
            "journal" => $"Receipt {c.Scope} was printed at {s.Money(c.Expected)}, the statement would say {s.Money(c.Actual)}.",
            "card" => $"The card processor settled {s.Money(c.Expected)} on receipt {c.Scope}, the statement would say {s.Money(c.Actual)}.",
            "cash" => $"Drawer {c.Scope} was counted at {s.Money(c.Expected)}, the sales would say {s.Money(c.Actual)} (limit {s.Money(c.Limit)}).",
            "count" => $"Register {c.Scope} closed with {c.Expected:0} sales, the statement would hold {c.Actual:0}.",
            _ when c.Expected == 0 => $"Serial {c.Scope} was still in the safe at {c.Store} at the closing scan, but would be booked as sold.",
            _ when c.Actual == 0 => c.Expected > 0
                ? $"Serial {c.Scope} is gone from the safe at {c.Store}, but no sale would carry it."
                : $"Serial {c.Scope} turned up in the safe at {c.Store}, but no return would carry it.",
            _ => $"Serial {c.Scope} moved {c.Expected:0} in the safe at {c.Store}, the statement would book {c.Actual:0}.",
        };
    }
}
