using StatementDesk;

namespace StatementDesk.Tests;

/// <summary>Small days worked out by hand. The arithmetic is written beside each case.</summary>
public class RuleTests
{
    static readonly Dictionary<string, decimal> Usd = new() { ["USD"] = 100m, ["CAD"] = 100m, ["EUR"] = 120m };

    static readonly Item Ring = new("RING", "Ring", true, false, 30m, Usd, ["US", "CA"]);
    static readonly Item Scarf = new("SCARF", "Scarf", false, false, 20m, Usd, ["US", "CA", "EU"]);
    static readonly Item Engrave = new("ENGRAVE", "Engraving", false, true, 0m,
        new Dictionary<string, decimal> { ["USD"] = 50m, ["EUR"] = 40m }, ["US", "CA", "EU"]);
    static readonly Item Misc = new("MISC", "Miscellaneous", false, false, 0m, Usd, ["US", "CA", "EU"]);

    static World Day(Store store, params Txn[] txns)
    {
        var w = new World();
        w.Stores[store.Id] = store;
        foreach (var i in new[] { Ring, Scarf, Engrave, Misc }) w.Items[i.Id] = i;
        foreach (var t in txns)
        {
            w.Txns[t.Id] = t;
            w.Journals[t.Receipt] = new(t.Receipt, store.Id, t.Total);
            foreach (var p in t.Payments.Where(p => p.Tender == "card"))
                w.Settlements[p.Auth!] = new(p.Auth!, store.Id, t.Receipt, p.Amount);
            foreach (var l in t.Lines.Where(l => l.Serial != null))
                w.Stocks[$"{l.Serial}@{store.Id}"] = new(l.Serial!, l.Item, store.Id, l.Qty > 0 ? 1 : 0, l.Qty > 0 ? 0 : 1);
        }
        foreach (var g in txns.GroupBy(t => t.Register))
            w.Shifts[$"{store.Id}/{g.Key}"] = new($"{store.Id}/{g.Key}", store.Id, g.Key, "2.4.0",
                g.Min(t => t.No), g.Max(t => t.No), g.Sum(t => t.Of("cash")));
        return w;
    }

    static readonly Store Us = new("US1", "Test US", "US", "USD", 2, 1m, false, 0.10m, 0.01m, 5m);
    static readonly Store Ca = new("CA1", "Test CA", "CA", "CAD", 2, 0.7m, false, 0.13m, 0.01m, 5m);
    static readonly Store Eu = new("EU1", "Test EU", "EU", "EUR", 2, 1.1m, true, 0.20m, 0.01m, 5m);

    static Payment Card(decimal amount, string auth) => new("card", amount, auth);
    static Payment Cash(decimal amount) => new("cash", amount, null);
    static Txn Sale(Store s, int no, Line line, params Payment[] pay) => new($"{s.Id}-1-{no}", s.Id, 1, no,
        $"{s.Id}1-{no}", "12:00", [line], pay, line.Amount + (s.PricesIncludeTax ? 0 : line.Tax));

    static (Cause cause, Dictionary<string, Verdict> verdicts) Only(World w)
    {
        var causes = Diagnosis.Causes(w);
        var cause = Assert.Single(causes);
        return (cause, cause.Fixes.ToDictionary(f => f.Id, f => Diagnosis.Judge(w, causes, cause, f)));
    }

    [Fact]
    public void A_clean_day_can_post()
    {
        // 100.00 + 10% tax = 110.00, paid by card; the same ring comes back for a refund of -110.00.
        var w = Day(Us,
            Sale(Us, 1, new("RING", "S1", 1, 100m, 0m, 100m, 10m), Card(110m, "a1")),
            Sale(Us, 2, new("RING", "S2", -1, 100m, 0m, -100m, -10m), Card(-110m, "a2")));
        Assert.Empty(Rules.Validate(w));
        Assert.DoesNotContain(Rules.Controls(w), c => c.Off);
        Assert.True(Rules.Ready(w, "US1"));
    }

    [Fact]
    public void Tax_inside_the_price_is_not_added_again()
    {
        // 120.00 with 20% inside holds 120 - 120/1.2 = 20.00 tax; the customer pays 120.00.
        var w = Day(Eu, Sale(Eu, 1, new("SCARF", null, 1, 120m, 0m, 120m, 20m), Card(120m, "a1")));
        Assert.True(Rules.Ready(w, "EU1"));
    }

    [Fact]
    public void Cash_rounding_is_one_store_setting_not_an_edit_to_each_sale()
    {
        // 100.00 * 1.13 = 113.00 pays exactly. 100.00 - 1.50 = 98.50, tax 12.805 -> 12.81, total 111.31, cash 111.30.
        // 100.00 - 0.50 = 99.50, tax 12.935 -> 12.94, total 112.44, cash 112.45.
        var w = Day(Ca,
            Sale(Ca, 1, new("SCARF", null, 1, 100m, 0m, 100m, 13m), Cash(113m)),
            Sale(Ca, 2, new("SCARF", null, 1, 100m, 1.5m, 98.5m, 12.81m), Cash(111.30m)),
            Sale(Ca, 3, new("SCARF", null, 1, 100m, 0.5m, 99.5m, 12.94m), Cash(112.45m)));
        Assert.Equal([0.01m, -0.01m], Rules.Validate(w).Select(i => i.Gap));
        var (cause, v) = Only(w);
        Assert.Equal("cash-rounding", cause.Kind);
        Assert.True(v["set-cash-step"].Accepted);
        Assert.Equal(["CA1"], v["set-cash-step"].Frees);
        Assert.True(v["match-total"].ValidationPasses is false || !v["match-total"].Accepted);
        Assert.False(v["match-total"].Accepted);
    }

    [Fact]
    public void A_lost_card_payment_is_restored_from_the_settlement_and_a_discount_is_refused()
    {
        // Total 110.00 paid 60.00 + 50.00; the upload kept only 60.00, so the gap is 50.00.
        var full = Sale(Us, 1, new("RING", "S1", 1, 100m, 0m, 100m, 10m), Card(60m, "a1"), Card(50m, "a2"));
        var w = Day(Us, full);
        w.Txns[full.Id] = full with { Payments = [full.Payments[0]] };
        var (cause, v) = Only(w);
        Assert.Equal("payment-missing", cause.Kind);
        Assert.Equal(50m, cause.Issues[0].Gap);
        Assert.True(v["restore-payment"].Accepted);
        Assert.False(v["match-total"].Accepted);
        Assert.Contains(v["match-total"].Reasons, r => r.Contains("settled 110.00 USD"));
        Assert.Contains(v["match-total"].Reasons, r => r.Contains("printed at 110.00 USD"));
    }

    [Fact]
    public void A_charge_the_register_took_but_did_not_write_becomes_a_line()
    {
        // Price includes tax: 120.00 + engraving 40.00 = 160.00 paid, the line is gone, gap 40.00.
        var full = Sale(Eu, 1, new("SCARF", null, 1, 120m, 0m, 120m, 20m), Card(160m, "a1")) with { Total = 160m };
        var (cause, v) = Only(Day(Eu, full));
        Assert.Equal("charge-line-missing", cause.Kind);
        Assert.Equal(40m, cause.Issues[0].Gap);
        Assert.True(v["add-line"].Accepted);
        Assert.False(v["lower-total"].Accepted);
    }

    [Fact]
    public void The_closing_scan_decides_which_serial_was_really_sold()
    {
        var sale = Sale(Us, 1, new("RING", "S-81", 1, 100m, 0m, 100m, 10m), Card(110m, "a1"));
        var w = Day(Us, sale);
        w.Txns[sale.Id] = sale with { Lines = [sale.Lines[0] with { Serial = "S-18" }] };
        w.Stocks["S-88@US1"] = new("S-88", "RING", "US1", 1, 1);
        w.Stores["US2"] = Us with { Id = "US2" };
        w.Stocks["S-18@US2"] = new("S-18", "RING", "US2", 1, 1);
        var (cause, v) = Only(w);
        Assert.Equal("serial-mismatch", cause.Kind);
        Assert.True(v["serial-S-81"].Accepted);
        Assert.False(v["serial-S-88"].Accepted);
        Assert.False(v["move-stock"].Accepted);
        Assert.True(v["serial-S-88"].ValidationPasses); // this is the trap: validation alone would let it through
        Assert.True(v["move-stock"].ValidationPasses);
    }

    [Fact]
    public void An_offline_copy_is_left_out_not_renumbered()
    {
        var sale = Sale(Us, 1, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Cash(110m));
        var w = Day(Us, sale);
        w.Txns["copy"] = sale with { Id = "copy", No = 9001 };
        var (cause, v) = Only(w);
        Assert.Equal("offline-copy", cause.Kind);
        Assert.Equal("copy", cause.Issues[0].Txn);
        Assert.True(v["leave-out"].Accepted);
        Assert.False(v["renumber"].Accepted);
        Assert.True(v["renumber"].ValidationPasses);
    }

    [Fact]
    public void Two_different_sales_under_one_receipt_are_not_called_a_copy()
    {
        var sale = Sale(Us, 1, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Cash(110m));
        var w = Day(Us, sale);
        w.Txns["other"] = sale with { Id = "other", No = 2, Time = "15:30" };
        Assert.All(Diagnosis.Causes(w), c => Assert.Equal("unknown", c.Kind));
        Assert.All(Diagnosis.Causes(w), c => Assert.Empty(c.Fixes));
    }

    [Fact]
    public void A_gap_in_the_numbers_is_filled_from_the_register()
    {
        var sales = Enumerable.Range(1, 3).Select(n =>
            Sale(Us, n, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Card(110m, "a" + n))).ToArray();
        var w = Day(Us, sales);
        w.Txns.Remove(sales[1].Id);
        w.Offline[sales[1].Id] = sales[1];
        var (cause, v) = Only(w);
        Assert.Equal("upload-gap", cause.Kind);
        Assert.True(v["pull-offline"].Accepted);
        Assert.False(v["accept-gap"].Accepted);
        Assert.True(v["accept-gap"].ValidationPasses);
    }

    [Fact]
    public void An_unreleased_item_is_released_not_swapped()
    {
        var w = Day(Eu, Sale(Eu, 1, new("RING", "S1", 1, 120m, 0m, 120m, 20m), Card(120m, "a1")));
        var (cause, v) = Only(w);
        Assert.Equal("item-not-released", cause.Kind);
        Assert.True(v["release-item"].Accepted);
        Assert.False(v["swap-item"].Accepted);
        Assert.True(v["swap-item"].ValidationPasses);
    }

    [Fact]
    public void A_drawer_short_beyond_its_limit_holds_the_statement_without_a_guess()
    {
        var w = Day(Us, Sale(Us, 1, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Cash(110m)));
        w.Shifts["US1/1"] = w.Shifts["US1/1"] with { CashCounted = 105m }; // 5.00 short, limit 5.00
        Assert.True(Rules.Ready(w, "US1"));
        w.Shifts["US1/1"] = w.Shifts["US1/1"] with { CashCounted = 104.99m };
        Assert.False(Rules.Ready(w, "US1"));
        var (cause, _) = Only(w);
        Assert.Equal("unknown", cause.Kind);
    }

    [Fact]
    public void Two_causes_on_one_drawer_can_be_fixed_in_either_order()
    {
        var sale = Sale(Us, 1, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Cash(110m));
        var lost = Sale(Us, 2, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Cash(110m));
        var w = Day(Us, sale, lost);
        w.Txns.Remove(lost.Id);
        w.Offline[lost.Id] = lost;
        w.Txns["copy1"] = sale with { Id = "copy1", No = 9001 };
        w.Txns["copy2"] = sale with { Id = "copy2", No = 9002 };
        foreach (var first in new[] { "offline-copy", "upload-gap" })
        {
            var causes = Diagnosis.Causes(w);
            Assert.Equal(2, causes.Count);
            var cause = causes.Single(c => c.Kind == first);
            Assert.True(Diagnosis.Judge(w, causes, cause, cause.Fixes[0]).Accepted);
            var next = w.Copy();
            cause.Fixes[0].Apply(next);
            var (_, v) = Only(next);
            Assert.Contains(v.Values, x => x.Accepted && x.Frees.SequenceEqual(["US1"]));
        }
    }

    [Fact]
    public void Without_a_receipt_journal_a_changed_total_is_refused()
    {
        var w = Day(Ca, Sale(Ca, 2, new("SCARF", null, 1, 100m, 1.5m, 98.5m, 12.81m), Cash(111.30m)));
        w.Journals.Clear();
        w.Missing.Add("journal");
        var (_, v) = Only(w);
        Assert.False(v["match-total"].Accepted);
        Assert.Contains(v["match-total"].Reasons, r => r.Contains("no receipt journal", StringComparison.OrdinalIgnoreCase));
    }

    [Fact]
    public void A_copy_and_a_missing_sale_that_cancel_out_can_still_be_fixed_in_either_order()
    {
        // Two sales closed, one lost and one doubled: 2 sales and 220.00 cash either way, so count and drawer look right.
        var sale = Sale(Us, 1, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Cash(110m));
        var lost = Sale(Us, 2, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Cash(110m));
        var w = Day(Us, sale, lost);
        w.Txns.Remove(lost.Id);
        w.Offline[lost.Id] = lost;
        w.Txns["copy"] = sale with { Id = "copy", No = 9001 };
        var causes = Diagnosis.Causes(w);
        Assert.Equal(2, causes.Count);
        Assert.All(causes, c => Assert.True(Diagnosis.Judge(w, causes, c, c.Fixes[0]).Accepted));
        Assert.All(causes, c => Assert.False(Diagnosis.Judge(w, causes, c, c.Fixes[1]).Accepted));
    }

    [Fact]
    public void Two_wrong_serials_on_one_sale_are_two_decisions_and_a_piece_in_the_safe_is_never_accepted()
    {
        Line a = new("RING", "S1", 1, 100m, 0m, 100m, 10m), b = new("RING", "S2", 1, 100m, 0m, 100m, 10m);
        var sale = Sale(Us, 1, a, Card(220m, "a1")) with { Lines = [a, b], Total = 220m };
        var w = Day(Us, sale);
        w.Txns[sale.Id] = sale with { Lines = [a with { Serial = "X1" }, b with { Serial = "X12" }] };
        w.Stocks["S9@US1"] = new("S9", "RING", "US1", 1, 1);
        for (var left = 2; left > 0; left--)
        {
            var causes = Diagnosis.Causes(w);
            Assert.Equal(left, causes.Count);
            var ok = causes[0].Fixes.Where(f => Diagnosis.Judge(w, causes, causes[0], f).Accepted).ToList();
            Assert.Equal(left, ok.Count); // either missing piece may be the one, the piece still in the safe may not
            Assert.DoesNotContain(ok, f => f.Id == "serial-S9");
            ok[0].Apply(w);
        }
        Assert.True(Rules.Ready(w, "US1"));
    }

    [Fact]
    public void A_full_size_export_is_diagnosed_quickly()
    {
        var w = Day(Us, [.. Enumerable.Range(1, 500).Select(n => Sale(Us, n, new("RING", "S" + n, 1, 100m, 0m, 100m, 10m), Card(110m, "a" + n)))]);
        foreach (var t in w.Txns.Values.ToList()) w.Txns[t.Id] = t with { Lines = [t.Lines[0] with { Serial = "X" + t.No }] };
        for (var i = 0; i < 2500; i++) w.Stocks[$"T{i}@US1"] = new($"T{i}", "RING", "US1", 1, 1);
        var clock = System.Diagnostics.Stopwatch.StartNew();
        Assert.Equal(500, Diagnosis.Causes(w).Count);
        Assert.True(clock.Elapsed < TimeSpan.FromSeconds(5), $"took {clock.Elapsed}");
    }

    [Fact]
    public void Copies_are_not_renumbered_when_no_journal_or_settlement_can_prove_a_second_sale()
    {
        var sale = Sale(Us, 1, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Cash(110m));
        var w = Day(Us, sale);
        w.Txns["copy"] = sale with { Id = "copy", No = 9001 };
        w.Journals.Clear(); w.Settlements.Clear(); w.Shifts.Clear(); w.Stocks.Clear();
        w.Missing.UnionWith(["journal", "settlements", "shifts", "stock"]);
        var (_, v) = Only(w);
        Assert.True(v["leave-out"].Accepted);
        Assert.False(v["renumber"].Accepted);
    }

    [Fact]
    public void An_item_without_serials_is_not_swapped_either()
    {
        // No stock scan follows a scarf, so only the line itself can say what was sold.
        var w = Day(Us, Sale(Us, 1, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Card(110m, "a1")));
        w.Items["SCARF"] = Scarf with { Entities = ["CA"] };
        var (_, v) = Only(w);
        Assert.True(v["release-item"].Accepted);
        Assert.False(v["swap-item"].Accepted);
    }

    [Fact]
    public void A_sale_that_lost_its_only_payment_is_not_called_a_split()
    {
        var sale = Sale(Us, 1, new("RING", "S1", 1, 100m, 0m, 100m, 10m), Card(110m, "a1"));
        var w = Day(Us, sale);
        w.Txns[sale.Id] = sale with { Payments = [] };
        var (cause, v) = Only(w);
        Assert.Equal("Card payment lost in the upload", cause.Title);
        Assert.DoesNotContain("split", cause.Summary);
        Assert.True(v["restore-payment"].Accepted);
    }

    [Fact]
    public void A_gap_is_not_said_to_have_only_valid_sales_around_it_when_one_failed()
    {
        var sales = Enumerable.Range(1, 3).Select(n =>
            Sale(Us, n, new("SCARF", null, 1, 100m, 0m, 100m, 10m), Card(110m, "a" + n))).ToArray();
        var w = Day(Us, sales);
        w.Txns.Remove(sales[1].Id);
        w.Offline[sales[1].Id] = sales[1];
        Assert.Contains("Every uploaded sale", Diagnosis.Causes(w).Single().Summary);
        w.Txns[sales[2].Id] = sales[2] with { Payments = [] };
        Assert.DoesNotContain("Every uploaded sale", Diagnosis.Causes(w).Single(c => c.Kind == "upload-gap").Summary);
    }

    [Fact]
    public void Two_item_names_that_start_alike_are_kept_apart()
    {
        Line a = new("BAG", null, 1, 100m, 0m, 100m, 10m), b = a with { Item = "BAG XL" };
        var sale = Sale(Us, 1, a, Card(220m, "a1")) with { Lines = [a, b], Total = 220m };
        var w = Day(Us, sale);
        w.Items["BAG"] = Scarf with { Id = "BAG", Name = "Bag" };
        w.Items["BAG XL"] = Scarf with { Id = "BAG XL", Name = "Large bag", Entities = ["CA"] };
        Assert.Equal("item-not-released-bag xl", Only(w).cause.Id);
    }
}
