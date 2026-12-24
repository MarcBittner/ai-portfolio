using AccessDesk;
using Azure.Storage.Blobs;

namespace AccessDesk.Tests;

/// <summary>The same promises for both stores. The Azure one runs against the storage emulator when BLOB_TEST_CONNECTION is set, as ci.sh does.</summary>
public class StoreTests
{
    sealed class Clock : TimeProvider
    {
        public DateTimeOffset Now = DateTimeOffset.UnixEpoch;
        public override DateTimeOffset GetUtcNow() => Now;
    }

    public static TheoryData<string> Kinds()
    {
        var kinds = new TheoryData<string> { "memory" };
        if (Environment.GetEnvironmentVariable("BLOB_TEST_CONNECTION") is { Length: > 0 }) kinds.Add("azure");
        return kinds;
    }

    static async Task<IStore> Open(string kind)
    {
        if (kind == "memory") return new MemoryStore(TimeProvider.System);
        // Pinned, because the emulator refuses a service version newer than itself.
        var container = new BlobContainerClient(Environment.GetEnvironmentVariable("BLOB_TEST_CONNECTION"), "test-" + Guid.NewGuid().ToString("N"), new BlobClientOptions(BlobClientOptions.ServiceVersion.V2024_08_04));
        await container.CreateAsync();
        return new BlobStore(container);
    }

    static Desk New() => Desk.From(TableFile.Sample());

    [Theory, MemberData(nameof(Kinds))]
    public async Task Of_twenty_publishers_at_once_exactly_one_wins(string kind)
    {
        var store = await Open(kind);
        var start = New();
        Assert.True(await store.Save("a", start, null));
        var tag = (await store.Load("a"))!.Value.Tag;
        var saves = await Task.WhenAll(Enumerable.Range(0, 20).Select(async i => { var mine = start with { Stamp = "s" + i }; return (mine.Stamp, Saved: await store.Save("a", mine, tag)); }));
        var winner = Assert.Single(saves, s => s.Saved);
        Assert.Equal(winner.Stamp, (await store.Load("a"))!.Value.Desk.Stamp);
    }

    [Theory, MemberData(nameof(Kinds))]
    public async Task A_new_desk_never_overwrites_one_that_is_there(string kind)
    {
        var store = await Open(kind);
        Assert.Null(await store.Load("a"));
        var first = New();
        Assert.True(await store.Save("a", first, null));
        Assert.False(await store.Save("a", New(), null));
        Assert.Equal(first.Site.Rows, (await store.Load("a"))!.Value.Desk.Site.Rows);
    }

    [Fact]
    public async Task A_save_whose_answer_got_lost_counts_as_saved()
    {
        if (Kinds().Count == 1) return;
        var store = await Open("azure");
        await store.Save("a", New(), null);
        var tag = (await store.Load("a"))!.Value.Tag;
        var mine = New();
        Assert.True(await store.Save("a", mine, tag));
        Assert.True(await store.Save("a", mine, tag));
        Assert.False(await store.Save("a", New(), tag));
    }

    [Fact]
    public async Task Memory_forgets_idle_desks_and_the_oldest_when_full()
    {
        var clock = new Clock();
        var size = Json.Write(New()).Length;
        var store = new MemoryStore(clock, size * 5 / 2);
        await store.Save("a", New(), null);
        clock.Now += TimeSpan.FromMinutes(1);
        await store.Save("b", New(), null);
        clock.Now += TimeSpan.FromMinutes(1);
        await store.Load("a");
        clock.Now += TimeSpan.FromMinutes(1);
        await store.Save("c", New(), null);
        Assert.Null(await store.Load("b"));
        Assert.NotNull(await store.Load("a"));
        clock.Now += TimeSpan.FromMinutes(121);
        Assert.Null(await store.Load("a"));
    }
}
