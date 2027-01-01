using FeeChange.Desk;
using FeeChange.FeeCalculator;

namespace FeeChange.Tests;

public sealed class BenchTests
{
    private static async Task<RunResult> Run(string change, string draft) =>
        await Bench.Run(Db.Open(), Changes.Find(change)!, draft);

    [Theory]
    [InlineData(2001, 2, 1, 2027, 1, 31, 25)]
    [InlineData(2001, 2, 1, 2027, 2, 1, 26)]
    [InlineData(2004, 2, 29, 2030, 2, 28, 25)]
    [InlineData(2004, 2, 29, 2030, 3, 1, 26)]
    public void Age_at_the_boundaries(int by, int bm, int bd, int y, int m, int d, int age) =>
        Assert.Equal(age, Calculator.Age(new DateOnly(by, bm, bd), new DateOnly(y, m, d)));

    [Fact]
    public async Task First_written_reason_code_breaks_the_ledger_file_and_nothing_else()
    {
        var run = await Run("reason", "first");
        var bad = run.Cases.SelectMany(c => c.Fields).Where(f => !f.Ok).ToList();
        Assert.NotEmpty(bad);
        Assert.All(bad, f => Assert.Equal("ledger", f.Program));
        Assert.Contains("37 characters", bad[0].New);
        Assert.False(run.Passed);
    }

    [Theory]
    [InlineData("reason")]
    [InlineData("age")]
    [InlineData("number")]
    public async Task Corrected_changes_pass(string change)
    {
        var run = await Run(change, "corrected");
        Assert.All(run.Cases.SelectMany(c => c.Fields), f => Assert.True(f.Ok, $"{f.Name}: {f.New}, expected {f.Expected}"));
        Assert.True(run.WayBackHolds);
        Assert.True(run.Passed);
    }

    [Fact]
    public async Task First_written_age_limit_fails_the_student_who_is_25()
    {
        var run = await Run("age", "first");
        Assert.False(run.Cases.Single(c => c.No == 2).Passed);
        Assert.True(run.Cases.Single(c => c.No == 1).Passed);
    }

    [Fact]
    public async Task First_written_long_number_is_cut_apart_in_the_ledger_file()
    {
        var run = await Run("number", "first");
        var ledger = run.Cases.Single(c => c.No == 9).Fields.Single(f => f.Program == "ledger");
        Assert.False(ledger.Ok);
        Assert.Contains("36 characters", ledger.New);
    }

    [Fact]
    public async Task The_new_reason_code_needs_the_loader_released_before_the_writer()
    {
        var run = await Run("reason", "corrected");
        Assert.False(run.Pairs.Single(p => p.NewWriter && !p.NewReader).Ok);
        Assert.True(run.Pairs.Single(p => !p.NewWriter && p.NewReader).Ok);
        Assert.True(run.Pairs.Single(p => p.NewWriter && p.NewReader).Ok);
        Assert.True(run.ReaderFirst);
    }
}
