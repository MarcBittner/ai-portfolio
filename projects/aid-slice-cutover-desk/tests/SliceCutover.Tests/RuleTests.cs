using SliceCutover.Domain;

namespace SliceCutover.Tests;

public class RuleTests
{
    // Worked out by hand. Old: half the annual award, times credits/12 cut to three decimals, cut to cents.
    [Theory]
    [InlineData(2000.00, 12, "C", 1000.00, 1000.00)]
    [InlineData(2000.00, 18, "C", 1000.00, 1000.00)]
    [InlineData(2000.00, 7, "C", 583.00, 583.33)]   // 7/12 = 0.583|33
    [InlineData(2000.00, 6, "C", 500.00, 500.00)]   // 0.5 exactly
    [InlineData(2000.00, 11, "C", 916.00, 916.67)]  // 0.916|67
    [InlineData(3130.00, 5, "C", 651.04, 652.08)]   // 1565 * 0.416 = 651.04; 1565 * 5/12 = 652.0833
    [InlineData(2000.00, 2, "C", 0, 0)]
    [InlineData(2000.00, 3, "C", 250.00, 250.00)]
    [InlineData(2000.00, 12, "W", 0, 0)]
    [InlineData(2825.25, 12, "C", 1412.62, 1412.63)] // 1412.625
    public void Term_amount(decimal annual, decimal credits, string status, decimal old, decimal exact)
    {
        Assert.Equal(old, Award.TermAmount(annual, credits, status, Arithmetic.LikeOldProgram));
        Assert.Equal(exact, Award.TermAmount(annual, credits, status, Arithmetic.Exact));
    }

    [Theory]
    [InlineData("amount DECIMAL(7,2)", "583.00", "0058300C")]
    [InlineData("amount DECIMAL(5,2)", "-12.5", "01250D")]
    [InlineData("amount DECIMAL(6,2)", "1234.56", "0123456C")]
    [InlineData("credits SMALLINT", "12", "000C")]
    [InlineData("status CHAR(1)", "C", "C3")]
    [InlineData("note CHAR(4)", "A1", "C1F14040")]
    public void Values_are_held_as_DB2_holds_them(string ddl, string value, string hex)
    {
        var column = Db2.ParseColumns(ddl).Single();
        var bytes = Db2.Encode(column, value);
        Assert.Equal(hex, Convert.ToHexString(bytes));
        Assert.True(Db2.Same(column, value, Db2.Decode(column, bytes)));
    }

    [Theory]
    [InlineData("credits SMALLINT", "7.5", "whole")]
    [InlineData("credits SMALLINT", "40000", "32767")]
    [InlineData("credits SMALLINT", "", "number")]
    [InlineData("credits SMALLINT", "seven", "number")]
    [InlineData("amount DECIMAL(7,2)", "100000.00", "5 digits")]
    [InlineData("amount DECIMAL(7,2)", "1.005", "2 decimals")]
    [InlineData("note CHAR(5)", "123456", "5")]
    [InlineData("note CHAR(20)", "Łukasik form", "Ł")]
    [InlineData("day DATE", "2026-02-30", "date")]
    public void Says_why_a_value_does_not_fit(string ddl, string value, string expected)
        => Assert.Contains(expected, Db2.WhyNotFit(Db2.ParseColumns(ddl).Single(), value));

    [Theory]
    [InlineData("amount DECIMAL(7,2)", "99999.99")]
    [InlineData("credits SMALLINT", "12.0")]
    [InlineData("note CHAR(6)", "Montré")]
    [InlineData("day DATE", "2028-02-29")]
    public void Accepts_what_fits(string ddl, string value)
        => Assert.Null(Db2.WhyNotFit(Db2.ParseColumns(ddl).Single(), value));

    [Theory]
    [InlineData("")]
    [InlineData("amount MONEY")]
    [InlineData("amount DECIMAL(40,2)")]
    [InlineData("amount DECIMAL(3,5)")]
    [InlineData("a CHAR(2), A CHAR(3)")]
    [InlineData("note CHAR(0)")]
    public void Refuses_column_lists_it_cannot_read(string ddl)
        => Assert.Throws<InputError>(() => Db2.ParseColumns(ddl));

    static readonly IReadOnlyList<Db2Column> Columns = Db2.ParseColumns("credits SMALLINT, amount DECIMAL(7,2)");

    static RowImage Row(string key, long version, string credits, string amount, bool touched = false)
        => new(key, version, new Dictionary<string, string> { ["credits"] = credits, ["amount"] = amount }, touched);

    [Fact]
    public void Rows_are_compared_by_version_first_and_value_second()
    {
        RowImage[] owner = [Row("a", 1, "12", "10.00"), Row("b", 3, "9", "7.50"), Row("c", 2, "7.5", "6.25"), Row("d", 4, "12", "10.00"), Row("e", 1, "6", "5.00"), Row("g", 1, "6", "5")];
        RowImage[] copy = [Row("a", 1, "12", "10"), Row("b", 2, "12", "10.00"), Row("c", 1, "12", "10.00"), Row("d", 4, "12", "9.00"), Row("f", 1, "3", "2.50"), Row("g", 2, "6", "5")];
        var found = Reconcile.Compare(owner, copy, Columns).ToDictionary(f => f.Key, f => f.State);
        Assert.Equal(RowState.InStep, found["a"]);
        Assert.Equal(RowState.NotArrived, found["b"]);
        Assert.Equal(RowState.DoesNotFit, found["c"]);
        Assert.Equal(RowState.ChangedBehind, found["d"]);  // same version, other value: nobody told the owner
        Assert.Equal(RowState.NotArrived, found["e"]);
        Assert.Equal(RowState.ChangedBehind, found["f"]);  // only in the copy
        Assert.Equal(RowState.ChangedBehind, found["g"]);  // the copy is ahead of its owner
    }

    [Fact]
    public void A_touched_copy_counts_as_changed_even_when_an_update_is_also_on_its_way()
    {
        var found = Reconcile.Compare([Row("a", 2, "9", "7.50")], [Row("a", 1, "12", "9.00", touched: true)], Columns);
        Assert.Equal(RowState.ChangedBehind, found.Single().State);
    }

    [Fact]
    public void Full_term_traffic_covers_every_kind_and_an_ordinary_week_misses_withdrawals()
    {
        var full = Traffic.Named("full-term").Select(r => r.Kind).ToList();
        Assert.Equal(48, full.Count);
        Assert.All(Traffic.Kinds, k => Assert.True(full.Count(x => x == k) >= Gate.PerKind, k));
        var week = Traffic.Named("ordinary-week").Select(r => r.Kind).ToList();
        Assert.True(week.Count >= Gate.Compared);
        Assert.DoesNotContain("Withdrawal", week);
    }
}
