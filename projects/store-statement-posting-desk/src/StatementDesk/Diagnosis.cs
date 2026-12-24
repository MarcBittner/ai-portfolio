namespace StatementDesk;

/// <summary>Turns many failed sales into few causes, and tries each possible fix on a copy of the day.</summary>
public static class Diagnosis
{
    /// <summary>Smallest cash amount in circulation, by currency. Not listed means 0.01.</summary>
    public static readonly Dictionary<string, decimal> CoinStep = new()
    {
        ["CAD"] = 0.05m, ["CHF"] = 0.05m, ["AUD"] = 0.05m, ["NZD"] = 0.10m, ["HKD"] = 0.10m, ["SGD"] = 0.05m,
        ["SEK"] = 1m, ["NOK"] = 1m, ["DKK"] = 0.50m, ["JPY"] = 1m, ["KRW"] = 10m,
    };

    record Match(string Kind, string Group, object? Data = null);

    public static List<Cause> Causes(World w)
    {
        var issues = Rules.Validate(w);
        var causes = issues.Select(i => (Issue: i, Match: Find(w, i))).GroupBy(x => (x.Match.Kind, x.Match.Group))
            .Where(g => g.Key.Kind != "unknown")
            .Select(g => Build(w, g.Key.Kind, g.Key.Group, g.Select(x => (x.Issue, x.Match.Data)).ToList())).ToList();

        var claimed = causes.SelectMany(c => c.Claims).ToHashSet();
        var open = issues.Where(i => Find(w, i).Kind == "unknown").ToList();
        foreach (var c in Rules.Controls(w).Where(c => c.Off && !claimed.Contains(c.Key)))
            open.Add(new("CONTROL", c.Store, null, c.Key, c.Diff, Rules.Describe(w, c)));
        foreach (var g in open.GroupBy(i => i.Store))
        {
            var list = g.ToList();
            causes.Add(new($"unknown-{g.Key}", "unknown", $"No known cause fits at {g.Key}",
                "The records disagree and none of the tests below explains the whole difference. No fix is offered, because any edit would be a guess.",
                list, list.SelectMany(i => MoneyTests(w, i)).Take(6).ToList(), "Ask the store for the receipt copy and the drawer count sheet.", [],
                list.Where(i => i.Rule == "CONTROL").Select(i => i.Shift!).ToHashSet()));
        }
        return causes;
    }

    static Match Find(World w, Issue i)
    {
        var t = i.Txn is null ? null : w.Txns[i.Txn];
        var s = w.Stores[i.Store];
        var none = new Match("unknown", i.Store);
        switch (i.Rule)
        {
            case "COPY":
                return SameSale(t!, Original(w, t!)) ? new("offline-copy", i.Shift!) : none;
            case "GAP":
                return MissingNumbers(w, w.Shifts[i.Shift!]).All(n => OfflineSale(w, i.Shift!, n) != null) ? new("upload-gap", i.Shift!) : none;
            case "ITEM":
                var id = i.Subject!;
                return w.Items.ContainsKey(id) ? new("item-not-released", id) : none;
            case "SERIAL":
                var line = t!.Lines.First(l => l.Serial == i.Subject);
                return new("serial-mismatch", $"{t.Id}-{line.Serial}", line);
            case "TOTAL":
                var service = MissingCharge(w, s, i.Gap);
                return service is null || !JournalAgrees(w, t!) ? none
                    : new("charge-line-missing", $"{i.Store}-{service.Id}-{w.Shifts.GetValueOrDefault(i.Shift!)?.PosVersion}", service);
            case "PAYMENT":
                var lost = LostPayments(w, t!);
                if (lost.Count > 0 && lost.Sum(x => x.Amount) == i.Gap) return new("payment-missing", i.Store, lost);
                return FitsCoins(s, t!) ? new("cash-rounding", i.Store) : none;
            default:
                return none;
        }
    }

    static Txn Original(World w, Txn copy) =>
        w.Live(copy.Store).Where(t => t.Receipt == copy.Receipt).MinBy(t => t.No)!;

    static bool SameSale(Txn a, Txn b) => a.Time == b.Time && a.Total == b.Total && a.Register == b.Register
        && a.Lines.SequenceEqual(b.Lines) && a.Payments.SequenceEqual(b.Payments);

    static List<int> MissingNumbers(World w, Shift shift)
    {
        var here = w.Live(shift.Store).Where(t => t.Register == shift.Register).Select(t => t.No).ToHashSet();
        return Enumerable.Range(shift.FirstNo, shift.LastNo - shift.FirstNo + 1)
            .Where(n => !here.Contains(n) && shift.AcceptedMissing?.Contains(n) != true).ToList();
    }

    static Txn? OfflineSale(World w, string shift, int no) => w.Offline.Values.FirstOrDefault(t => t.ShiftId == shift && t.No == no);

    static bool JournalAgrees(World w, Txn t) => w.Journals.GetValueOrDefault(t.Receipt)?.Total == t.Total;

    /// <summary>What a customer pays for one unit of a service, tax included.</summary>
    static decimal Charged(Store s, decimal price) => s.PricesIncludeTax ? price : price + s.TaxOn(price);

    static Item? MissingCharge(World w, Store s, decimal gap) => gap <= 0 ? null
        : w.Items.Values.FirstOrDefault(i => i.Service && i.Prices.TryGetValue(s.Currency, out var p) && Charged(s, p) == gap);

    static List<Settlement> LostPayments(World w, Txn t) => w.Settlements.Values
        .Where(x => x.Receipt == t.Receipt && x.Store == t.Store && t.Payments.All(p => p.Auth != x.Auth)).ToList();

    static bool FitsCoins(Store s, Txn t) => CoinStep.TryGetValue(s.Currency, out var step) && step != s.CashStep
        && t.Paid == Rules.Due(t, step);

    static List<Evidence> MoneyTests(World w, Issue i)
    {
        if (i.Rule is not ("TOTAL" or "PAYMENT")) return [new(null, i.Text)];
        var s = w.Stores[i.Store];
        var t = w.Txns[i.Txn!];
        var lost = LostPayments(w, t);
        var charge = MissingCharge(w, s, i.Gap);
        var list = new List<Evidence>
        {
            !w.Has("settlements") ? new(null, "Lost card payment: no settlement file was supplied")
                : lost.Count == 0 ? new(false, $"Lost card payment: the settlement file has nothing extra on receipt {t.Receipt}")
                : new(lost.Sum(x => x.Amount) == i.Gap, $"Lost card payment: the settlement file has {s.Money(lost.Sum(x => x.Amount))} on receipt {t.Receipt} that the upload lacks, the gap is {s.Money(i.Gap)}"),
            i.Rule == "TOTAL" ? new(charge != null, charge != null
                    ? $"Charge without a line: the gap of {s.Money(i.Gap)} is exactly one {charge.Name}"
                    : $"Charge without a line: no service costs {s.Money(i.Gap)}")
                : new(false, "Charge without a line: the lines do add up to the sale total"),
        };
        var step = CoinStep.GetValueOrDefault(s.Currency, 0.01m);
        list.Add(!t.Payments.Any(p => p.Tender == "cash") ? new(false, "Cash rounding: the sale was not paid in cash")
            : new(i.Rule == "PAYMENT" && FitsCoins(s, t), $"Cash rounding: rounded to {step} {s.Currency} the customer owes {s.Money(Rules.Due(t, step))}, paid {s.Money(t.Paid)}"));
        return list;
    }

    static Cause Build(World w, string kind, string group, List<(Issue Issue, object? Data)> found)
    {
        var issues = found.Select(f => f.Issue).ToList();
        var first = issues[0];
        var s = w.Stores[first.Store];
        var txns = issues.Where(i => i.Txn != null).Select(i => w.Txns[i.Txn!]).DistinctBy(t => t.Id).ToList();
        var n = txns.Count;
        var sales = n == 1 ? "1 sale" : $"{n} sales";
        var claims = txns.SelectMany(t => Keys(t)).ToHashSet();
        var id = $"{kind}-{group}".Replace('/', '-').ToLowerInvariant();
        var tests = MoneyTests(w, first);
        Cause Make(string title, string summary, IReadOnlyList<Evidence> evidence, string? next, params Fix[] fixes) =>
            new(id, kind, title, summary, issues, evidence, next, fixes, claims);

        switch (kind)
        {
            case "charge-line-missing":
            {
                var service = (Item)found[0].Data!;
                var price = service.Prices[s.Currency];
                var version = w.Shifts.GetValueOrDefault(first.Shift!)?.PosVersion;
                var regs = string.Join(" and ", txns.Select(t => t.Register).Distinct().Order());
                if (version != null)
                {
                    var other = w.Txns.Values.Count(t => t.Lines.Any(l => l.Item == service.Id) && w.Shifts.GetValueOrDefault(t.ShiftId)?.PosVersion != version);
                    var good = w.Txns.Values.Count(t => t.Lines.Any(l => l.Item == service.Id) && w.Shifts.GetValueOrDefault(t.ShiftId)?.PosVersion == version);
                    tests.Add(new(good == 0, $"POS extension {version}: {n} of {n + good} sales with {service.Name.ToLowerInvariant()} lost the line. Other versions: 0 of {other}"));
                }
                return Make($"POS extension charges {service.Name.ToLowerInvariant()} but writes no line",
                    $"The customer paid {s.Money(Charged(s, price))} for {service.Name.ToLowerInvariant()} on {sales} at {s.Name}. The amount is in the sale total, but the line never reached the transaction.",
                    tests, version is null ? null : $"This comes back tomorrow until register {regs} at {s.Id} is taken off extension {version}.",
                    new Fix("add-line", $"Add the {service.Name.ToLowerInvariant()} line", $"Writes {service.Id} at {s.Money(price)} on {sales}. Total and payments stay as the customer saw them.", x =>
                        Each(x, txns, t => t with { Lines = [.. t.Lines, new(service.Id, null, 1, price, 0, price, s.TaxOn(price))] })),
                    new Fix("lower-total", "Lower the sale total to the lines", "The quick edit: makes total and lines agree.", x =>
                        Each(x, txns, t => t with { Total = Rules.LineSum(s, t) })));
            }
            case "payment-missing":
            {
                var gap = issues.Sum(i => i.Gap);
                var two = found.All(f => ((List<Settlement>)f.Data!).Count == 1 && w.Txns[f.Issue.Txn!].Payments.Count(p => p.Tender == "card") == 1);
                return Make(two ? "Second card payment lost in the upload" : "Card payment lost in the upload",
                    two ? $"{sales} at {s.Name} {(n == 1 ? "was" : "were")} split over two cards. The processor settled both, the upload kept one. {s.Money(gap)} is missing."
                        : $"The processor settled card payments on {sales} at {s.Name} that the upload does not have. {s.Money(gap)} is missing.",
                    tests, "The card processor has settled this money. Only the payment lines are missing.",
                    new Fix("restore-payment", "Restore the payment from the settlement file", $"Adds the settled card payment, with its authorisation, to {sales}.", x =>
                    {
                        foreach (var f in found)
                        {
                            var t = x.Txns[f.Issue.Txn!];
                            x.Txns[t.Id] = t with { Payments = [.. t.Payments, .. ((List<Settlement>)f.Data!).Select(p => new Payment("card", p.Amount, p.Auth))] };
                        }
                    }),
                    MatchTotal(s, txns, "Book the gap as a discount"));
            }
            case "cash-rounding":
            {
                var step = CoinStep[s.Currency];
                var cash = w.Live(s.Id).Where(t => t.Payments.Any(p => p.Tender == "cash")).ToList();
                tests.Add(new(true, $"{cash.Count(t => t.Paid == Rules.Due(t, step))} of {cash.Count} cash sales at {s.Id} fit rounding to {step}. Head office is set to {s.CashStep}"));
                return Make($"Cash rounding is not set up for {s.Name}",
                    $"The registers round cash to {step} {s.Currency}, head office expects it to the cent. {sales} {(n == 1 ? "fails" : "fail")} by a few cents.",
                    tests, null,
                    new Fix("set-cash-step", $"Set cash rounding to {step} {s.Currency} for this store", "One store setting. No sale is edited, and the cents post to the rounding account.", x =>
                        x.Stores[s.Id] = x.Stores[s.Id] with { CashStep = step }),
                    MatchTotal(s, txns, "Change each sale total to the cash taken"));
            }
            case "offline-copy":
            {
                var shift = w.Shifts.GetValueOrDefault(first.Shift!);
                var evidence = new List<Evidence>
                {
                    new(true, $"{sales} with the same receipt number, time, lines and payments as an earlier one"),
                };
                if (shift != null) evidence.Add(new(true, $"The new numbers start at {txns.Min(t => t.No)}, the register closed at {shift.LastNo}"));
                return Make($"Register {first.Shift} sent {sales} twice",
                    $"{sales} at {s.Name} arrived a second time under new transaction numbers. Posted as they are, {s.Money(txns.Sum(t => t.Total))} of sales would count twice.",
                    evidence, null,
                    new Fix("leave-out", "Leave the copies out of the statement", $"Keeps the first upload of each sale and marks {sales} as copies. Nothing is deleted.", x =>
                        Each(x, txns, t => t with { Excluded = $"Copy of {Original(w, t).Id}" })),
                    new Fix("renumber", "Give the copies new receipt numbers", "The quick edit: drops their serials too, so every receipt and serial is used once.", x =>
                        Each(x, txns, t => t with { Receipt = t.Receipt + "-B", Lines = [.. t.Lines.Select(l => l with { Serial = null })] })));
            }
            case "upload-gap":
            {
                var shift = w.Shifts[first.Shift!];
                var missing = MissingNumbers(w, shift).Select(no => OfflineSale(w, shift.Id, no)!).ToList();
                foreach (var t in missing) claims.UnionWith(Keys(t));
                claims.Add($"count:{shift.Id}");
                var clean = Rules.Validate(w).All(i => i.Store != s.Id || i.Txn is null);
                return Make($"Register {shift.Id} still holds {missing.Count} {(missing.Count == 1 ? "sale" : "sales")}",
                    $"{(clean ? $"Every uploaded sale at {s.Name} passes validation, but the" : "The")} register closed with {shift.LastNo - shift.FirstNo + 1} sales and {missing.Count} did not arrive, worth {s.Money(missing.Sum(t => t.Total))}.",
                    [
                        new(true, $"Missing numbers: {string.Join(", ", missing.Select(t => t.No))}"),
                        new(true, $"All {missing.Count} are in the register's offline store, taken {missing.Min(t => t.Time)} to {missing.Max(t => t.Time)}"),
                    ], null,
                    new Fix("pull-offline", "Pull the sales from the register's offline store", $"Uploads {string.Join(" and ", missing.Select(t => t.Receipt))}. Each goes through the same validation.", x =>
                    {
                        foreach (var t in missing) { x.Txns[t.Id] = t; x.Offline.Remove(t.Id); }
                    }),
                    new Fix("accept-gap", "Accept the shift without them", "The quick way: closes the number gap and posts what is here.", x =>
                        x.Shifts[shift.Id] = shift with { AcceptedMissing = [.. shift.AcceptedMissing ?? [], .. missing.Select(t => t.No)] }));
            }
            case "item-not-released":
            {
                var item = w.Items[group];
                var entities = issues.Select(i => w.Stores[i.Store].Entity).Distinct().Order().ToList();
                var where = string.Join(" and ", issues.Select(i => i.Store).Distinct().Order());
                return Make($"{item.Name} is not released to company {string.Join(", ", entities)}",
                    $"The piece was sold {(n == 1 ? "once" : n + " times")} at {where}, but head office only knows it in {(item.Entities.Count == 0 ? "no company" : string.Join(", ", item.Entities))}. The sales are right, the item master is behind.",
                    [
                        new(true, $"Item {item.Id} exists at head office, released to: {(item.Entities.Count == 0 ? "none" : string.Join(", ", item.Entities))}"),
                        new(true, $"All {n} failed sales are in company {string.Join(", ", entities)}"),
                    ], null,
                    new Fix("release-item", $"Release {item.Id} to {string.Join(", ", entities)}", "One change to the item master. No sale is edited.", x =>
                        x.Items[item.Id] = item with { Entities = [.. item.Entities, .. entities] }),
                    new Fix("swap-item", "Move the lines to item MISC", "The quick edit: puts a catch-all item on the sale in place of the real piece.", x =>
                        Each(x, txns, t => t with { Lines = [.. t.Lines.Select(l => l.Item == item.Id ? l with { Item = "MISC", Serial = null } : l)] })));
            }
            default:
            {
                var t = txns[0];
                var line = (Line)found[0].Data!;
                var serial = line.Serial!;
                var item = w.Items.GetValueOrDefault(line.Item)?.Name ?? line.Item;
                var sold = w.Live(t.Store).SelectMany(o => o.Lines).Select(l => l.Serial).ToHashSet();
                // A piece missing at the closing scan comes first, so the cut at four cannot hide it.
                var possible = w.Stocks.Values.Where(x => x.Store == t.Store && x.Item == line.Item && x.Before > 0 && !sold.Contains(x.Serial))
                    .OrderBy(x => x.After).ThenBy(x => x.Serial, StringComparer.Ordinal).ToList();
                var candidates = possible.Take(4).ToList();
                var elsewhere = w.Stocks.Values.FirstOrDefault(x => x.Serial == serial && x.Store != t.Store && x.Before > 0);
                var evidence = new List<Evidence>();
                if (elsewhere != null)
                    evidence.Add(new(elsewhere.After == 0, $"{serial} belongs to {elsewhere.Store}. The closing scan there {(elsewhere.After > 0 ? "still found it" : "did not find it")}"));
                evidence.AddRange(candidates.Select(c => new Evidence(c.After == 0, $"{c.Serial}, same item at {t.Store}: the closing scan {(c.After > 0 ? "still found it" : "did not find it")}")));
                foreach (var c in possible) claims.Add($"stock:{c.Key}");
                var fixes = candidates.Select(c => new Fix($"serial-{c.Serial}", $"Change the serial to {c.Serial}", $"Says that {c.Serial} was the piece sold on receipt {t.Receipt}.", x =>
                    Each(x, [t], o => o with { Lines = [.. o.Lines.Select(l => l.Serial == serial ? l with { Serial = c.Serial } : l)] }))).ToList();
                if (elsewhere != null)
                    fixes.Add(new("move-stock", $"Move {serial} from {elsewhere.Store} to {t.Store}", "The quick way: the serial is then in stock where it was sold.", x =>
                    {
                        x.Stocks[elsewhere.Key] = elsewhere with { Before = 0 };
                        x.Stocks[$"{serial}@{t.Store}"] = new(serial, line.Item, t.Store, 1, 0);
                    }));
                return Make($"Serial {serial} was sold at {t.Store}, but is not in its stock",
                    $"Receipt {t.Receipt} at {s.Name} sells {item} with a serial the store never had. Each serial is one piece, so the wrong choice leaves a missing piece in one safe and a ghost in another.",
                    evidence, fixes.Count == 0 ? "Ask the store to read the serial from the guarantee card." : null, [.. fixes]);
            }
        }
    }

    static IEnumerable<string> Keys(Txn t) =>
        [$"journal:{t.Receipt}", $"card:{t.Receipt}", $"cash:{t.ShiftId}", $"count:{t.ShiftId}", .. t.Lines.Where(l => l.Serial != null).Select(l => $"stock:{l.Serial}@{t.Store}")];

    static void Each(World w, List<Txn> txns, Func<Txn, Txn> edit)
    {
        foreach (var t in txns) w.Txns[t.Id] = edit(w.Txns[t.Id]);
    }

    static Fix MatchTotal(Store s, List<Txn> txns, string title) => new("match-total", title,
        "The quick edit: a discount on the largest line makes the sale equal its payments.", x => Each(x, txns, t =>
        {
            var gap = t.Total - t.Paid;
            var at = t.Lines.Select((l, i) => (l, i)).MaxBy(y => y.l.Amount).i;
            var line = t.Lines[at];
            var target = line.Amount + (s.PricesIncludeTax ? 0 : line.Tax) - gap;
            var amount = s.PricesIncludeTax ? target : s.Round(target / (1 + s.TaxRate));
            // Not every total can be reached with tax on top. Trying the neighbours finds it when it can.
            var unit = s.Round(1m) / (decimal)Math.Pow(10, s.Decimals);
            if (!s.PricesIncludeTax)
                amount = new[] { amount, amount - unit, amount + unit }.FirstOrDefault(a => a + s.TaxOn(a) == target, amount);
            var changed = line with { Amount = amount, Discount = line.Qty * line.Price - amount, Tax = s.TaxOn(amount) };
            return t with { Lines = [.. t.Lines.Select((l, i) => i == at ? changed : l)], Total = t.Paid };
        }));

    /// <summary>
    /// A fix is accepted when its sales pass validation, a source backs what it writes, and no control is left off, unless another open cause accounts for that control.
    /// Drawer and count are totals over many sales, so another cause may show there only after this fix. A receipt or a serial
    /// is one thing: it is excused only if it was off already, never if this fix put it off.
    /// </summary>
    public static Verdict Judge(World w, IReadOnlyList<Cause> causes, Cause cause, Fix fix)
    {
        var after = w.Copy();
        fix.Apply(after);
        var before = Rules.Controls(w).ToDictionary(c => c.Key);
        var oldIssues = Rules.Validate(w).Select(i => i.Key).ToHashSet();
        var targets = cause.Issues.Select(i => i.Key).ToHashSet();
        var bad = Rules.Validate(after).Where(i => targets.Contains(i.Key) || !oldIssues.Contains(i.Key)).ToList();
        var reasons = bad.Select(i => $"Still fails validation: {i.Text}.").ToList();

        var stores = cause.Stores.ToHashSet();
        var excused = causes.Where(c => c.Id != cause.Id).SelectMany(c => c.Claims).ToHashSet();
        var controls = Rules.Controls(after);
        var changed = new List<ControlChange>();
        var disagree = false;
        foreach (var c in controls)
        {
            var old = before.GetValueOrDefault(c.Key);
            if (old?.Diff == c.Diff && !(c.Off && stores.Contains(c.Store))) continue;
            changed.Add(new(c.Kind, c.Scope, c.Store, old?.Diff ?? 0, c.Diff, c.Off));
            var excuse = excused.Contains(c.Key) && (c.Kind is "cash" or "count" || old?.Off == true);
            if (c.Off && !excuse) { reasons.Add(Rules.Describe(after, c)); disagree = true; }
        }
        var kept = controls.Select(c => c.Key).ToHashSet();
        foreach (var c in before.Values.Where(c => c.Off && !kept.Contains(c.Key)))
            changed.Add(new(c.Kind, c.Scope, c.Store, c.Diff, 0, false));
        var unproven = Unproven(w, after, cause).ToList();
        reasons.AddRange(unproven);

        var ready = Rules.ReadyStores(w);
        return new(reasons.Count == 0, bad.Count == 0, disagree ? "do not agree" : unproven.Count > 0 ? "not proven" : "agree", reasons, changed,
            Rules.ReadyStores(after).Where(s => !ready.Contains(s)).Order().ToList());
    }

    /// <summary>What the fix writes on a sale that no control can check: another item, or a new total or receipt without a journal.</summary>
    static IEnumerable<string> Unproven(World w, World after, Cause cause)
    {
        foreach (var id in cause.Issues.Where(i => i.Txn != null).Select(i => i.Txn!).Distinct())
        {
            var (old, now) = (w.Txns[id], after.Txns[id]);
            foreach (var (a, b) in old.Lines.Zip(now.Lines).Where(x => x.First.Item != x.Second.Item))
                yield return $"Receipt {old.Receipt} sold {a.Item}. No source says it was {b.Item}.";
            if (w.Has("journal")) continue;
            if (old.Total != now.Total) yield return $"No receipt journal was supplied to prove a new total for {old.Receipt}.";
            if (old.Receipt != now.Receipt) yield return $"No receipt journal was supplied to prove that receipt {now.Receipt} exists.";
        }
    }
}
