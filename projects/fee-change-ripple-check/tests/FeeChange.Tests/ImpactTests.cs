using FeeChange.Contracts;
using FeeChange.Desk;

namespace FeeChange.Tests;

public sealed class ImpactTests
{
    private static async Task<Impact> Analyze(string change, string draft, IReadOnlyList<IBankProgram>? programs = null, string extra = "")
    {
        await using var work = await Db.Open().Scratch();
        return await Impact.Analyze(work.Db, Changes.Find(change)!.For(draft), programs ?? Impact.Programs(), extra);
    }

    [Fact]
    public async Task New_reason_code_reaches_all_five_programs_and_says_the_column_is_too_small()
    {
        var impact = await Analyze("reason", "first");
        Assert.Equal(["accounts", "branch", "calculator", "ledger", "statements"], impact.Touched.Keys.Order());
        Assert.Contains(impact.Touched["ledger"], w => w.Contains("STUDENT") && w.Contains("does not fit"));
        Assert.Contains(impact.Touched["ledger"], w => w.Contains("fee_charge.reason"));
    }

    [Fact]
    public async Task Moving_only_the_age_limit_touches_the_calculator_and_the_audit_point_the_account_service()
    {
        var impact = await Analyze("age", "corrected");
        Assert.Equal(["accounts", "calculator"], impact.Touched.Keys.Order());
    }

    [Fact]
    public async Task Longer_number_as_first_written_reaches_every_reader_of_the_column()
    {
        var impact = await Analyze("number", "first");
        foreach (var key in new[] { "accounts", "calculator", "ledger", "statements", "branch" })
            Assert.Contains(key, impact.Touched.Keys);
        Assert.Contains(impact.Touched["statements"], w => w.Contains("fee_charge.account_no"));
    }

    private sealed class Mailing : IBankProgram
    {
        public string Key => "mailing";
        public string Name => "Mailing run";
        public string Job => "test only";
        public IReadOnlyList<string> Reads(Release release) => ["SELECT account_no FROM account"];
    }

    [Fact]
    public async Task A_new_program_that_reads_the_column_appears_without_anyone_listing_it()
    {
        var impact = await Analyze("number", "first", [.. Impact.Programs(), new Mailing()]);
        Assert.Contains(impact.Touched["mailing"], w => w.Contains("account.account_no"));
    }

    [Fact]
    public async Task A_new_database_view_that_reads_the_column_appears_too()
    {
        // The first draft cannot alter a column under a view, so the view comes with the corrected one.
        var impact = await Analyze("reason", "first", extra: "CREATE VIEW waiver_report AS SELECT reason FROM fee_charge");
        Assert.Contains(impact.OtherReaders, w => w.Contains("waiver_report") && w.Contains("fee_charge.reason"));
    }
}
