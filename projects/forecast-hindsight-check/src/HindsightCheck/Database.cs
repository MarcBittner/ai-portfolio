using Npgsql;

namespace HindsightCheck;

public static class Database
{
    public static NpgsqlDataSource Source(string url, string schema)
    {
        var csb = url.StartsWith("postgres") && url.Contains("://") ? FromUrl(new Uri(url)) : new NpgsqlConnectionStringBuilder(url);
        csb.SearchPath = $"{schema},public";
        csb.MaxPoolSize = 12;
        return NpgsqlDataSource.Create(csb);
    }

    static NpgsqlConnectionStringBuilder FromUrl(Uri u)
    {
        var user = u.UserInfo.Split(':', 2).Select(Uri.UnescapeDataString).ToArray();
        var socket = System.Web.HttpUtility.ParseQueryString(u.Query)["host"];
        var csb = new NpgsqlConnectionStringBuilder { Host = socket ?? u.Host, Username = user[0], Database = u.AbsolutePath.Trim('/') };
        if (user.Length > 1) csb.Password = user[1];
        if (u.Port > 0) csb.Port = u.Port;
        return csb;
    }

    /// <summary>Everything here is sample data, so each start builds its own schema from nothing.</summary>
    public static async Task Create(NpgsqlDataSource source, string schema)
    {
        using var reader = new StreamReader(typeof(Database).Assembly.GetManifestResourceStream("HindsightCheck.schema.sql")!);
        await using var db = await source.OpenConnectionAsync();
        await db.Run((await reader.ReadToEndAsync()).Replace("{schema}", schema));
        await db.ReloadTypesAsync();
    }
}

public static class Views
{
    const string Status = """
        case when received_at is null then case when due_at < (select now from platform) then 'missing' else 'due' end
             when received_at > due_at then 'late' else 'on_time' end
        """;

    public static async Task<object> State(NpgsqlDataSource source)
    {
        await using var db = await source.OpenConnectionAsync();
        var arrivals = await db.List($"select init_time, half, due_at, received_at, origin, {Status} from arrival order by init_time, half",
            r => new { init = r.GetDateTime(0), half = r.GetString(1), dueAt = r.GetDateTime(2), receivedAt = r.IsDBNull(3) ? (DateTime?)null : r.GetDateTime(3),
                       backfilled = !r.IsDBNull(4) && r.GetString(4) == "backfill", status = r.GetString(5) });
        var states = (await db.List("select id, state, message from delivery order by ord",
            r => (Id: r.GetString(0), State: r.GetString(1), Message: r.GetString(2)))).ToDictionary(d => d.Id);
        var (files, bytes) = await Checker.LakeSize(db);
        return new
        {
            now = await db.One<DateTime>("select now from platform"),
            stations = SampleData.Stations,
            deliveries = SampleData.Deliveries.Select(d => new { d.Id, d.Title, d.What, states[d.Id].State, states[d.Id].Message }),
            arrivals,
            lake = new { files, bytes, commits = await db.One<int>("select count(*)::int from lake_commit") },
        };
    }

    public static async Task<string> Metrics(NpgsqlDataSource source)
    {
        await using var db = await source.OpenConnectionAsync();
        var parts = await db.List($"select {Status}, count(*) from arrival group by 1", r => (Status: r.GetString(0), N: r.GetInt64(1)));
        var held = await db.One<long>("select count(*) from delivery where state = 'held'");
        var (files, bytes) = await Checker.LakeSize(db);
        long N(string s) => parts.Where(p => p.Status == s).Sum(p => p.N);
        return $"""
            # TYPE run_parts_late gauge
            run_parts_late {N("late")}
            # TYPE run_parts_missing gauge
            run_parts_missing {N("missing")}
            # TYPE deliveries_held gauge
            deliveries_held {held}
            # TYPE lake_files gauge
            lake_files {files}
            # TYPE lake_bytes gauge
            lake_bytes {bytes}

            """;
    }
}
