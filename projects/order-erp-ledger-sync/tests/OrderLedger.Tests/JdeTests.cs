using Xunit;

namespace OrderLedger.Tests;

public class JdeF0911Tests
{
    static F0911Batch Build(params (string Doc, string Ref, IReadOnlyList<JournalLine> Lines)[] js) =>
        JdeF0911.Build(js.Select(j => (j.Doc, j.Ref, new DateTime(2026, 12, 9, 12, 0, 0, DateTimeKind.Utc), j.Lines)), GlAccountMap.Default(), "B261209");

    [Fact]
    public void Julian_date_is_1000_times_years_since_1900_plus_day_of_year()
    {
        Assert.Equal(126343, JdeF0911.JulianDate(new DateTime(2026, 12, 9)));
        Assert.Equal(124060, JdeF0911.JulianDate(new DateTime(2024, 2, 29)));
        Assert.Equal(100001, JdeF0911.JulianDate(new DateTime(2000, 1, 1)));
    }

    [Fact]
    public void A_posted_order_becomes_three_f0911_rows_that_net_to_zero_with_credits_negative()
    {
        var sub = 3700L;
        var tax = OrderMath.Tax(sub);
        var b = Build(("DOC-1", "ORD-7", OrderMath.Journal(sub, tax)));
        Assert.Equal(3, b.RowCount);
        Assert.Equal(new[] { "100.1200", "100.4000", "100.2200" }, b.Rows.Select(r => r.VNANI));
        Assert.Equal(new[] { "40.05", "-37.00", "-3.05" }, b.Rows.Select(r => r.VNAA));
        Assert.All(b.Rows, r => { Assert.Equal("JE", r.VNDCT); Assert.Equal("AA", r.VNLT); Assert.Equal(7, r.VNDOC); Assert.Equal(126343, r.VNDGJ); Assert.Equal("ORD-7", r.VNEDTN); });
        Assert.Equal(new[] { 1, 2, 3 }, b.Rows.Select(r => r.VNEDLN));
        Assert.Equal(b.DebitTotal, b.CreditTotal);
    }

    [Fact]
    public void Batches_sort_by_external_ref_and_csv_has_one_row_per_line()
    {
        var b = Build(("D2", "ORD-9", OrderMath.Journal(100, 8)), ("D1", "ORD-10", OrderMath.Journal(200, 17)));
        Assert.Equal("ORD-10", b.Rows[0].VNEDTN);
        var csv = JdeF0911.ToCsv(b).TrimEnd('\n').Split('\n');
        Assert.Equal(1 + 6, csv.Length);
        Assert.StartsWith("VNEDUS,VNEDBT", csv[0]);
    }

    [Fact]
    public void An_adjustment_continues_the_line_numbers_of_its_sale()
    {
        var b = Build(("JE-000002", "ORD-1", new[] { new JournalLine("1200", 0, 500), new JournalLine("4000", 500, 0) }),
                      ("JE-000001", "ORD-1", OrderMath.Journal(100, 8)));
        Assert.Equal(new[] { 1, 2, 3, 4, 5 }, b.Rows.Select(r => r.VNEDLN));
        Assert.Equal("-5.00", b.Rows[3].VNAA);
    }

    [Fact]
    public void An_unmapped_account_fails_the_batch_instead_of_posting_to_a_wrong_account()
    {
        var ex = Assert.Throws<UnmappedAccountException>(() => Build(("D", "ORD-1", new[] { new JournalLine("9999", 100, 0) })));
        Assert.Equal("9999", ex.Account);
    }
}
