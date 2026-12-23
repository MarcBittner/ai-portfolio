using Dapper;
using Npgsql;

namespace CardCustody.Api;

public static class Seed
{
    public static async Task Schema(NpgsqlDataSource db)
    {
        using var stream = typeof(Seed).Assembly.GetManifestResourceStream("CardCustody.Api.Db.001_schema.sql")!;
        using var reader = new StreamReader(stream);
        await using var c = await db.OpenConnectionAsync();
        await c.ExecuteAsync(await reader.ReadToEndAsync());
    }

    public static async Task IfEmpty(NpgsqlDataSource db, Store store)
    {
        await using var c = await db.OpenConnectionAsync();
        if (await c.ExecuteScalarAsync<int>("SELECT count(*)::int FROM locations") == 0) await Sample(store);
    }

    public static async Task Reset(NpgsqlDataSource db, Store store)
    {
        await using (var c = await db.OpenConnectionAsync())
            await c.ExecuteAsync("TRUNCATE movements, cards, transfers, locations RESTART IDENTITY");
        await Sample(store);
    }

    private static string[] Range(int from, int to) => Enumerable.Range(from, to - from + 1).Select(n => $"PC-{n:D6}").ToArray();

    private static async Task Sample(Store s)
    {
        var head = await s.AddLocation("Head office", "office", 20);
        var rotterdam = await s.AddLocation("Rotterdam port office", "office", 10);
        var manila = await s.AddLocation("Manila crewing office", "office", 10);
        var heron = await s.AddLocation("MV Northern Heron", "ship", 8);
        var meridian = await s.AddLocation("MV Cape Meridian", "ship", 8);
        var tern = await s.AddLocation("MT Silver Tern", "ship", 6);

        const string clerk = "Ana (head office)";
        await s.Receive(head, Range(1, 96), clerk);
        async Task Deliver(int to, int from, int last, string receiver)
        {
            var id = await s.Dispatch(head, to, Range(from, last), clerk);
            var sent = Range(from, last);
            await s.CheckIn(id, sent, receiver);
        }
        await Deliver(rotterdam, 1, 18, "Joris (Rotterdam)");
        await Deliver(manila, 19, 32, "Liza (Manila)");
        await Deliver(heron, 33, 44, "Master, Northern Heron");
        await Deliver(tern, 45, 49, "Master, Silver Tern");
        var shortId = await s.Dispatch(head, meridian, Range(50, 58), clerk);
        await s.CheckIn(shortId, Range(50, 57), "Master, Cape Meridian");
        await s.Destroy(rotterdam, Range(1, 2), "Joris (Rotterdam)", "Petra", "sleeve water damaged");
        await s.Dispatch(head, tern, Range(59, 66), clerk);
    }
}
