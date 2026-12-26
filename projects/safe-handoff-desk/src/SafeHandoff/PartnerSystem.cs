using System.Net;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace SafeHandoff;

/// <summary>
/// Stands in for the partner's own system: its own web server on a private port and its own database file.
/// The key in the address decides: the same key and content is one copy, the same key with other content is refused.
/// </summary>
public sealed class PartnerSystem : IAsyncDisposable
{
    readonly WebApplication app;
    readonly string connection;
    public Uri Address { get; private set; } = new("http://127.0.0.1/");

    public PartnerSystem(string folder, TimeSpan silence)
    {
        Directory.CreateDirectory(folder);
        connection = $"Data Source={Path.Combine(folder, "partner-v1.db")};Default Timeout=10";
        using (var c = Open()) Exec(c, "CREATE TABLE IF NOT EXISTS copies(key TEXT PRIMARY KEY, body TEXT NOT NULL, first TEXT NOT NULL, at INTEGER NOT NULL)");

        using var flow = ExecutionContext.SuppressFlow();
        app = Task.Run(() => Build(silence)).GetAwaiter().GetResult();
    }

    /// <summary>Runs without the caller's async context: a test host follows that context and would take this second server for its own.</summary>
    WebApplication Build(TimeSpan silence)
    {
        var builder = WebApplication.CreateSlimBuilder(new WebApplicationOptions { ApplicationName = typeof(PartnerSystem).Assembly.GetName().Name });
        builder.Logging.ClearProviders();
        builder.WebHost.UseUrls().ConfigureKestrel(k => k.Listen(IPAddress.Loopback, 0));
        var app = builder.Build();

        app.MapPut("/handoffs/{key}", async (string key, HttpRequest request) =>
        {
            var body = await new StreamReader(request.Body).ReadToEndAsync();
            var fault = request.Headers["X-Demo-Fault"].ToString();
            if (fault == "refuse") return Results.Json(new { reason = "The fund is closed until next month." }, statusCode: 422);
            if (fault == "lost") { await Task.Delay(silence); return Results.StatusCode(503); }
            using var c = Open();
            var added = Exec(c, "INSERT OR IGNORE INTO copies(key,body,first,at) VALUES($1,$2,$2,$3)", key, body, DateTimeOffset.UtcNow.ToUnixTimeSeconds()) == 1;
            var same = added || Text(c, "SELECT first FROM copies WHERE key=$1", key) == body;
            if (fault == "saved") await Task.Delay(silence);
            return same ? Results.Json(new { key }, statusCode: added ? 201 : 200) : Results.Json(new { reason = "The partner already holds an earlier version under this key." }, statusCode: 409);
        });
        app.MapGet("/handoffs/{key}", (string key) =>
        {
            using var c = Open();
            return Text(c, "SELECT body FROM copies WHERE key=$1", key) is { } body ? Results.Text(body, "application/json") : Results.NotFound();
        });
        app.MapDelete("/handoffs/{key}/facts/{fact}", (string key, string fact) =>
        {
            using var c = Open();
            Exec(c, "BEGIN IMMEDIATE");
            if (Text(c, "SELECT body FROM copies WHERE key=$1", key) is { } body)
            {
                var facts = JsonSerializer.Deserialize<SortedDictionary<string, string>>(body)!;
                facts.Remove(fact);
                Exec(c, "UPDATE copies SET body=$2, first='' WHERE key=$1", key, JsonSerializer.Serialize(facts));
            }
            Exec(c, "COMMIT");
            return Results.NoContent();
        });
        return app;
    }

    public async Task Start()
    {
        await app.StartAsync();
        Address = new Uri(app.Urls.First());
    }

    public void Purge(TimeSpan idle) { using var c = Open(); Exec(c, "DELETE FROM copies WHERE at<$1", (DateTimeOffset.UtcNow - idle).ToUnixTimeSeconds()); }
    public void Forget(string key) { using var c = Open(); Exec(c, "DELETE FROM copies WHERE key=$1", key); }
    public int Copies() { using var c = Open(); return int.Parse(Text(c, "SELECT cast(count(*) AS TEXT) FROM copies")!); }

    SqliteConnection Open() { var c = new SqliteConnection(connection); c.Open(); return c; }
    static int Exec(SqliteConnection c, string sql, params object[] args) { using var cmd = Cmd(c, sql, args); return cmd.ExecuteNonQuery(); }
    static string? Text(SqliteConnection c, string sql, params object[] args) { using var cmd = Cmd(c, sql, args); return cmd.ExecuteScalar() as string; }
    static SqliteCommand Cmd(SqliteConnection c, string sql, object[] args)
    {
        var cmd = c.CreateCommand();
        cmd.CommandText = sql;
        for (var i = 0; i < args.Length; i++) cmd.Parameters.AddWithValue("$" + (i + 1), args[i]);
        return cmd;
    }

    public async ValueTask DisposeAsync() => await app.DisposeAsync();
}
