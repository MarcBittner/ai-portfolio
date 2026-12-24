namespace StatementDesk;

/// <summary>The shapes the screen reads.</summary>
public static class View
{
    static readonly (string Kind, string Name)[] ControlKinds =
    [
        ("journal", "Receipt journal"), ("card", "Card settlement"), ("cash", "Drawer count"), ("count", "Register sale count"), ("stock", "Serials that left the safe"),
    ];

    public static object Day(Desk desk)
    {
        var (w, states, changes) = desk.Read();
        var causes = Diagnosis.Causes(w);
        var issues = Rules.Validate(w);
        var ready = Rules.ReadyStores(w);
        static decimal Dollars(World day, string store) => Math.Round(day.Live(store).Sum(t => t.Total) * day.Stores[store].UsdRate);
        decimal Usd(string store) => Dollars(w, store);
        return new
        {
            date = Sample.Day,
            statements = w.Stores.Values.Select(s => new
            {
                store = s.Id, s.Name, s.Currency, s.Decimals,
                statement = Desk.StatementId(s.Id),
                sales = w.Live(s.Id).Count(),
                value = w.Live(s.Id).Sum(t => t.Total),
                usd = Usd(s.Id),
                failed = issues.Where(i => i.Store == s.Id && i.Txn != null).Select(i => i.Txn).Distinct().Count(),
                causes = causes.Where(c => c.Stores.Contains(s.Id)).Select(c => new { c.Id, c.Title }),
                state = states[s.Id] != "open" ? states[s.Id] : ready.Contains(s.Id) ? "ready" : "held",
            }).OrderBy(x => x.state switch { "held" => 0, "stopped" => 1, "ready" => 2, _ => 3 }).ThenBy(x => x.store),
            causes = causes.Select(c =>
            {
                var best = c.Fixes.Select(f => (Fix: f, Verdict: Diagnosis.Judge(w, causes, c, f))).FirstOrDefault(x => x.Verdict.Accepted);
                var frees = best.Verdict?.Frees ?? [];
                // The value that will post: a fix can leave copies out or add sales that were missing.
                var after = w.Copy();
                best.Fix?.Apply(after);
                return new
                {
                    c.Id, c.Title, stores = c.Stores.Order(),
                    sales = c.Issues.Where(i => i.Txn != null).Select(i => i.Txn).Distinct().Count(),
                    heldUsd = c.Stores.Sum(Usd), frees, freesUsd = frees.Sum(s => Dollars(after, s)),
                };
            }).OrderByDescending(c => c.freesUsd).ThenByDescending(c => c.heldUsd),
            changes,
        };
    }

    public static object CauseDetail(World w, IReadOnlyList<Cause> causes, Cause c)
    {
        var first = w.Stores[c.Stores.First()];
        return new
        {
            c.Id, c.Kind, c.Title, c.Summary, c.FollowUp, stores = c.Stores.Order(),
            fingerprint = Desk.Fingerprint(w, c),
            evidence = c.Evidence,
            sales = c.Issues.Select(i =>
            {
                var t = i.Txn is null ? null : w.Txns[i.Txn];
                var s = w.Stores[i.Store];
                return new
                {
                    s.Currency, s.Decimals, receipt = t?.Receipt, number = t?.No, time = t?.Time, total = t?.Total, paid = t?.Paid,
                    lines = t is null ? (decimal?)null : Rules.LineSum(s, t), problem = i.Text,
                };
            }),
            fixes = c.Fixes.Select(f => (Fix: f, Verdict: Diagnosis.Judge(w, causes, c, f))).OrderByDescending(x => x.Verdict.Accepted).Select(x => new
            {
                x.Fix.Id, x.Fix.Title, x.Fix.Detail, x.Verdict.Accepted, x.Verdict.ValidationPasses, moneyAndStock = x.Verdict.Money, x.Verdict.Frees,
                reasons = x.Verdict.Reasons.Take(4), moreReasons = Math.Max(0, x.Verdict.Reasons.Count - 4),
                controls = x.Verdict.Controls.OrderByDescending(k => k.OffAfter).Take(6).Select(k => new
                {
                    name = ControlKinds.First(n => n.Kind == k.Kind).Name, scope = k.Kind == "stock" ? $"{k.Scope} at {k.Store}" : k.Scope, k.Before, k.After, k.OffAfter,
                    money = k.Kind is "journal" or "card" or "cash", w.Stores[k.Store].Currency, w.Stores[k.Store].Decimals,
                }),
            }),
        };
    }

    public static object Statement(Desk desk, string store)
    {
        var (w, state, steps, vouchers) = desk.Statement(store);
        var s = w.Stores[store];
        var causes = Diagnosis.Causes(w).Where(c => c.Stores.Contains(store));
        var controls = Rules.Controls(w).Where(c => c.Store == store).ToList();
        return new
        {
            store, s.Name, s.Currency, s.Decimals, s.UsdRate, statement = Desk.StatementId(store),
            state = state != "open" ? state : Rules.Ready(w, store) ? "ready" : "held",
            sales = w.Live(store).Count(),
            leftOut = w.Txns.Values.Where(t => t.Store == store && t.Excluded != null).Select(t => new { t.Id, t.Receipt, t.Excluded }),
            value = w.Live(store).Sum(t => t.Total),
            causes = causes.Select(c => new { c.Id, c.Title }),
            controls = ControlKinds.Select(k => (k.Name, k.Kind, Rows: controls.Where(c => c.Kind == k.Kind).ToList())).Select(k => new
            {
                k.Name, money = k.Kind is "journal" or "card" or "cash",
                expected = k.Rows.Sum(c => c.Expected), actual = k.Rows.Sum(c => c.Actual), off = k.Rows.Count(c => c.Off), rows = k.Rows.Count,
            }),
            steps,
            vouchers,
            receivableLeft = vouchers.SelectMany(v => v.Entries).Where(e => e.Account.StartsWith("1100")).Sum(e => e.Debit - e.Credit),
        };
    }
}
