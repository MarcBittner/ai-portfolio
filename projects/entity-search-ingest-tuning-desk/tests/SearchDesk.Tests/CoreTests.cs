using SearchDesk;
using Xunit;

public class CoreTests
{
    static readonly Engine E = new(3000);

    [Fact]
    public void Norm_folds_diacritics_case_and_punctuation() =>
        Assert.Equal("jose garcia muller strasse", Text.Norm("José García-MÜLLER  Straße"));

    [Theory]
    [InlineData("mohammed al rashid")]
    [InlineData("garcia")]
    [InlineData("al ras")]
    [InlineData("hernandez")]
    [InlineData("zzzz unknown")]
    public void Index_returns_exactly_the_matches_a_full_scan_returns(string q)
    {
        var scan = E.Search(q, "scan");
        var idx = E.Search(q, "index");
        Assert.Equal(scan.Matches, idx.Matches);
        Assert.Equal(scan.Hits.Select(h => h.Id), idx.Hits.Select(h => h.Id));
    }

    [Fact]
    public void Index_examines_far_fewer_rows_than_the_scan()
    {
        var scan = E.Search("mohammed al rashid", "scan");
        var idx = E.Search("mohammed al rashid", "index");
        Assert.True(idx.Examined * 20 < scan.Examined);
    }

    [Fact]
    public void Query_under_three_characters_falls_back_to_scan_and_says_so()
    {
        var r = E.Search("al", "index");
        Assert.Equal("scan", r.Used);
        Assert.Contains(r.Advice, a => a.Contains("under 3 characters"));
    }

    [Fact]
    public void Ingest_rejects_bad_records_and_reports_why()
    {
        var rep = E.Ingest(new RawRecord[]
        {
            new("t-1", "", "US", null), new("t-2", "Ok Name", "USA", null), new("t-3", "Valid Person", "US", null),
        });
        Assert.Equal(1, rep.Added);
        Assert.Equal(new[] { 0, 1 }, rep.Rejected.Select(r => r.Index));
    }

    [Fact]
    public void Resending_a_record_is_unchanged_and_changing_it_replaces_the_old_row()
    {
        E.Ingest(new RawRecord[] { new("t-10", "Quuxington Zed", "US", null) });
        Assert.Equal(1, E.Ingest(new RawRecord[] { new("t-10", "Quuxington Zed", "US", null) }).Unchanged);
        var up = E.Ingest(new RawRecord[] { new("t-10", "Quuxington Zed", "CA", null) });
        Assert.Equal(1, up.Updated);
        var r = E.Search("quuxington", "index");
        Assert.Equal(1, r.Matches);
        Assert.Equal("CA", r.Hits[0].Country);
    }

    [Fact]
    public void Oversized_or_empty_batches_are_refused()
    {
        Assert.Throws<ArgumentException>(() => E.Ingest(Array.Empty<RawRecord>()));
        Assert.Throws<ArgumentException>(() => E.Ingest(new RawRecord[Engine.MaxBatch + 1]));
    }
}
