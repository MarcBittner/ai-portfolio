using Migration;
using Xunit;

public class PipelineTests
{
    static readonly Customer Lakeside = SampleData.Customers[0];

    static async Task<Pipeline> Fresh()
    {
        var p = new Pipeline(Database.Open(Environment.GetEnvironmentVariable("DATABASE_URL")
            ?? throw new InvalidOperationException("DATABASE_URL is not set")));
        await p.Init();
        await p.Reset();
        return p;
    }

    [Fact]
    public async Task DryRunWritesNothingAndPredictsTheLoad()
    {
        var p = await Fresh();
        var export = SampleData.Export(Lakeside, false);
        var dry = await p.Run(Lakeside, export, dryRun: true);
        var again = await p.Run(Lakeside, export, dryRun: true);
        var load = await p.Run(Lakeside, export, dryRun: false);
        Assert.Equal(dry.Files, again.Files);
        Assert.Equal(dry.Files, load.Files);
        Assert.True(load.Reconciliation!.Matches);
    }

    [Fact]
    public async Task RerunAfterAFailureFinishesWithoutDuplicates()
    {
        var p = await Fresh();
        var export = SampleData.Export(Lakeside, false);
        var broken = await p.Run(Lakeside, export, dryRun: false, failAfterBatches: 2);
        Assert.Equal("interrupted", broken.Status);
        Assert.False(broken.Reconciliation!.Matches);
        var rerun = await p.Run(Lakeside, export, dryRun: false);
        Assert.Equal(2 * Pipeline.BatchSize, rerun.Files.Sum(f => f.Unchanged));
        Assert.True(rerun.Reconciliation!.Matches);
        var third = await p.Run(Lakeside, export, dryRun: false);
        Assert.Equal(0, third.Files.Sum(f => f.New + f.Changed));
    }

    [Fact]
    public async Task CorrectedExportOnlyAddsAndChangesWhatDiffers()
    {
        var p = await Fresh();
        await p.Run(Lakeside, SampleData.Export(Lakeside, false), dryRun: false);
        var fixedRun = await p.Run(Lakeside, SampleData.Export(Lakeside, true), dryRun: false);
        Assert.True(fixedRun.Files.Sum(f => f.New) > 0);
        Assert.InRange(fixedRun.Files.Sum(f => f.Changed), 1, fixedRun.Files.Sum(f => f.Unchanged) / 10);
        Assert.Single(fixedRun.Rejects);
        Assert.True(fixedRun.Reconciliation!.Matches);
    }

    [Fact]
    public void RefusedRowsSayWhichColumnAndWhyAndChildrenFollow()
    {
        var (rows, rejects, _) = Contract.Check(Contract.Orders,
            "order_id,patient_id,hcpcs,ordered_on,status\nO-1,P-1,e0601,03/04/2025,Open\nO-2,P-2,E0601,2025-03-04,open\nO-3,P-1,601,2025-03-04,open\n",
            new HashSet<string> { "P-1" }, SampleData.Today);
        Assert.Equal("2025-03-04", Assert.Single(rows).Values["ordered_on"]);
        Assert.Equal(["patient_id", "hcpcs"], rejects.Select(r => r.Column));
    }

    [Fact]
    public void QuotedCommasStayInOneCell() =>
        Assert.Equal(["a", "Blue Plan, \"R\""], Contract.ParseCsv("a,\"Blue Plan, \"\"R\"\"\"\n")[0]);

    [Fact]
    public async Task LiveNeedsACleanLoadAndIsCountedBySegment()
    {
        var p = await Fresh();
        var db = Database.Open(Environment.GetEnvironmentVariable("DATABASE_URL")!);
        Assert.False(await Onboarding.Stamp(db, Lakeside.Id, "live", SampleData.Today));
        await p.Run(Lakeside, SampleData.Export(Lakeside, false), dryRun: false);
        Assert.True(await Onboarding.Stamp(db, Lakeside.Id, "live", SampleData.Today));
        var report = Onboarding.Report(await Onboarding.All(db));
        Assert.Equal(5, report.Single(s => s.Segment == "Enterprise").Live);
        Assert.Equal(4, report.Single(s => s.Segment == "Small business").Live);
    }
}
