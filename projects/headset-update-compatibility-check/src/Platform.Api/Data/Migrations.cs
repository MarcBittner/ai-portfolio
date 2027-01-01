namespace Platform.Api.Data;

/// <summary>
/// Steps only add. The release that is live keeps working after a step has run,
/// so a new column is nullable and nothing is renamed or dropped.
/// </summary>
public static class Migrations
{
    private static readonly string[][] Steps =
    [
        [
            "CREATE TABLE sessions (id VARCHAR(32) NOT NULL PRIMARY KEY, closed_at VARCHAR(40) NULL)",
            """
            CREATE TABLE results (
              session_id VARCHAR(32) NOT NULL, result_id VARCHAR(64) NOT NULL, headset INT NOT NULL, step_id INT NOT NULL,
              outcome VARCHAR(20) NOT NULL, score INT NOT NULL, seconds INT NOT NULL, recorded_at VARCHAR(40) NOT NULL,
              hints_used INT NULL, received_at VARCHAR(40) NOT NULL, late INT NOT NULL,
              CONSTRAINT pk_results PRIMARY KEY (session_id, result_id),
              CONSTRAINT uq_results_step UNIQUE (session_id, headset, step_id))
            """,
            """
            CREATE TABLE deliveries (id VARCHAR(32) NOT NULL PRIMARY KEY, session_id VARCHAR(32) NOT NULL,
              headset INT NOT NULL, result_id VARCHAR(64) NOT NULL, status INT NOT NULL, note VARCHAR(400) NOT NULL)
            """,
        ],
        ["ALTER TABLE results ADD paused_seconds INT NULL"],
    ];

    public static int Latest => Steps.Length;

    public static async Task ApplyAsync(Database db, int? upTo = null)
    {
        var create = "CREATE TABLE schema_version (version INT NOT NULL PRIMARY KEY)";
        await db.ExecuteAsync(db.Provider == Provider.Sqlite
            ? create.Replace("CREATE TABLE", "CREATE TABLE IF NOT EXISTS")
            : $"IF OBJECT_ID('schema_version') IS NULL {create}");
        if (db.Provider == Provider.Sqlite) await db.ExecuteAsync("PRAGMA journal_mode=WAL");
        var done = (await db.QueryAsync("SELECT version FROM schema_version", r => r.GetInt32(0))).DefaultIfEmpty(0).Max();
        for (var version = done + 1; version <= (upTo ?? Latest); version++)
        {
            foreach (var statement in Steps[version - 1]) await db.ExecuteAsync(statement);
            await db.ExecuteAsync("INSERT INTO schema_version (version) VALUES (@v)", ("@v", version));
        }
    }
}
