using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;

// The SQL tests and the API test share one database.
[assembly: CollectionBehavior(DisableTestParallelization = true)]

namespace HandoffDesk.Tests;

public abstract class StoreContract
{
    protected abstract Task<IStore?> Create();

    async Task With(Func<IStore, Desk, Task> test)
    {
        var store = await Create();
        if (store is null) return;
        await store.Reset();
        await test(store, new Desk(store));
    }

    static async Task<List<string>> Ids(IStore s, string cause) =>
        (await s.Load()).Failures.Where(f => f.Cause == cause).Select(f => f.StudentId).ToList();

    [Fact]
    public Task SeedHasSixBlocked() => With(async (s, _) => Assert.Equal(6, (await s.Load()).Failures.Count));

    [Fact]
    public Task ReplayBeforeFixStaysBlockedAndCountsTheAttempt() => With(async (s, desk) =>
    {
        var result = await desk.Replay(await Ids(s, "mapping"));
        Assert.Equal((0, 3), (result.Recovered, result.StillBlocked));
        Assert.All((await s.Load()).Failures.Where(f => f.Cause == "mapping"), f => Assert.Equal(2, f.Attempts));
    });

    [Fact]
    public Task ReplayAfterFixWritesEachStepOnce() => With(async (s, desk) =>
    {
        await s.ApplyFix("mapping");
        var ids = await Ids(s, "mapping");
        var first = await desk.Replay(ids);
        var again = await desk.Replay(ids);
        Assert.Equal((3, 9, 3), (first.Recovered, first.NewRecords, first.AlreadyInPlace));
        Assert.Equal((0, 12), (again.NewRecords, again.AlreadyInPlace));
    });

    [Fact]
    public Task TimeoutNeedsNoFix() => With(async (s, desk) =>
        Assert.Equal(2, (await desk.Replay(await Ids(s, "timeout"))).Recovered));

    [Fact]
    public Task ParallelReplaysDoNotDuplicate() => With(async (s, _) =>
    {
        var wins = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ => s.CompleteStep("APP-1045", 4, "x")));
        Assert.Single(wins, w => w);
    });

    [Fact]
    public Task DecisionAppearsInTheReview() => With(async (s, _) =>
    {
        await s.Decide(new Decision("gate", "term starts soon"));
        Assert.Contains("term starts soon", Desk.Review(await s.Load()));
    });
}

public sealed class MemoryStoreTests : StoreContract
{
    protected override Task<IStore?> Create() => Task.FromResult<IStore?>(new MemoryStore());
}

public sealed class SqlStoreTests : StoreContract
{
    protected override async Task<IStore?> Create()
    {
        var conn = Environment.GetEnvironmentVariable("HANDOFF_SQL");
        if (conn is null) return null;
        var store = new SqlStore(conn);
        await store.Migrate();
        return store;
    }
}

public sealed class DraftTests
{
    [Fact]
    public async Task TemplatePassesItsOwnCheck()
    {
        var s = await new MemoryStore().Load();
        Assert.Null(Drafts.Problem(Drafts.Template(s), s));
    }

    [Fact]
    public async Task DraftThatDropsAStudentOrClaimsSuccessIsRejected()
    {
        var s = await new MemoryStore().Load();
        Assert.Contains("did not name", Drafts.Problem("Six students are waiting.", s));
        Assert.Contains("claimed", Drafts.Problem(Drafts.Template(s) + " This is now fixed.", s));
    }
}

public sealed class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task EndpointsAnswerAndRejectBadInput()
    {
        var http = factory.CreateClient();
        Assert.True((await http.GetAsync("/health")).IsSuccessStatusCode);
        Assert.True((await http.GetAsync("/api/board")).IsSuccessStatusCode);
        Assert.Equal(404, (int)(await http.PostAsync("/api/causes/timeout/fix", null)).StatusCode);
        Assert.Equal(404, (int)(await http.GetAsync("/api/students/nobody")).StatusCode);
        Assert.Equal(422, (int)(await http.PostAsJsonAsync("/api/decision", new { option = "gate", reason = "" })).StatusCode);
    }
}
