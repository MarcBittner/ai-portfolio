using System.Data;
using System.Diagnostics;
using System.Text.Json;
using System.Text.RegularExpressions;
using Npgsql;

namespace Rehearsal.Api;

public class Rehearser(ScratchServer server)
{
    static readonly TimeSpan Limit = TimeSpan.FromSeconds(15);

    public async Task<Result> Run(Release release, Options options, int? cutAt, CancellationToken ct)
    {
        options.Validate();
        var tables = SqlScript.Tables(release.Tables);
        var script = SqlScript.Migration(release.Migration);
        var oldQueries = SqlScript.Queries(release.OldQueries, release.OldVersion);
        var newQueries = SqlScript.Queries(release.NewQueries, release.NewVersion);
        if (cutAt is { } cut && (cut < 1 || cut > script.Count(s => !s.IsSetting)))
            throw new InputException($"There is no step {cut} to cut.");

        return await InScratch(server, async (db, token) =>
        {
            var run = new Rehearsal(db, options, oldQueries, newQueries, release.OldVersion, release.NewVersion, cutAt, token);
            await run.Prepare(tables);
            await run.Play(script);
            Judge.Decide(run.Result, options, release.OldVersion, release.NewVersion);
            if (run.Result.Cut is { } report)
                run.Result.Cut = report with { Recovered = run.Result.Steps.All(s => s.Error is null) };
            return run.Result;
        }, ct);
    }

    public static async Task<T> InScratch<T>(ScratchServer server, Func<ScratchDatabase, CancellationToken, Task<T>> work, CancellationToken ct)
    {
        await using var db = await server.Open(ct);
        using var clock = CancellationTokenSource.CreateLinkedTokenSource(ct);
        clock.CancelAfter(Limit);
        try { return await work(db, clock.Token); }
        catch (Exception e) when (clock.IsCancellationRequested && !ct.IsCancellationRequested && e is OperationCanceledException or NpgsqlException { InnerException: TimeoutException })
        {
            throw new InputException($"The rehearsal took longer than {Limit.TotalSeconds:0} seconds and was stopped. Use fewer rows or a shorter script.");
        }
    }

    public static async Task Apply(NpgsqlConnection c, List<Statement> tables, CancellationToken ct)
    {
        for (var i = 0; i < tables.Count; i++)
        {
            try { await c.Run(tables[i].Sql, ct); }
            catch (PostgresException e) when (e.SqlState.StartsWith("53") || e.MessageText.Contains("could not write"))
            {
                throw new InputException($"Current tables, statement {i + 1} needs more space than the scratch database allows. Insert fewer rows; a few thousand are enough.");
            }
            catch (PostgresException e) { throw new InputException($"Current tables, statement {i + 1}: {e.MessageText}"); }
        }
        var names = await c.List("SELECT relname::text FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'", r => Sql.Quote(r.GetString(0)), ct);
        if (names.Count > 0) await c.Run($"ANALYZE {string.Join(", ", names)}", ct);
    }
}

/// <summary>One play of one script. Everything it reports was read back from PostgreSQL.</summary>
sealed partial class Rehearsal(
    ScratchDatabase db, Options options, List<NamedQuery> oldQueries, List<NamedQuery> newQueries,
    string oldVersion, string newVersion, int? cutAt, CancellationToken ct)
{
    record Relation(uint Oid, string Name, bool IsIndex, uint File, uint IndexOf, long Read, long Written);
    record Known(string Name, long Rows);
    record Read(QueryResult Result, List<Dictionary<string, string?>> Rows);

    const string LockNotAvailable = "55P03", ActiveTransaction = "25001";

    readonly Dictionary<uint, Known> known = [];
    readonly List<string> settings = [];
    readonly HashSet<string> compared = [], broken = [];
    Dictionary<string, Read> firstReads = [];
    NpgsqlConnection migration = null!, app = null!, watcher = null!, blocker = null!;

    public Result Result { get; } = new();

    public async Task Prepare(List<Statement> tables)
    {
        migration = await db.Guest(ct);
        app = await db.Guest(ct);
        blocker = await db.Guest(ct);
        watcher = await db.Watcher(ct);
        await Rehearser.Apply(migration, tables, ct);
        await app.Run("SET lock_timeout = '20ms'", ct);
        foreach (var (oid, name) in await CurrentTables())
        {
            var rows = await migration.Scalar<long>($"SELECT count(*) FROM {Sql.Quote(name)}", ct);
            known[oid] = new(name, rows);
            Result.RehearsalRows[name] = rows;
        }
        if (known.Count == 0) throw new InputException("Current tables: the script creates no table.");
        await InRolledBack(async () => firstReads = await ReadAll(oldQueries));
        var broken = (await Try(oldQueries)).FirstOrDefault(q => !q.Ok);
        if (broken is not null)
            throw new InputException($"Queries of {oldVersion}: '{broken.Query}' already fails on the current tables. {broken.Error}");
    }

    public async Task Play(List<MigrationStatement> script)
    {
        var index = 0;
        var numbered = script.Select(s => (Statement: s, Index: s.IsSetting ? 0 : ++index)).ToList();
        var rolledOut = false;
        foreach (var unit in numbered.GroupBy(s => s.Statement.Unit).Select(g => g.ToList()))
        {
            if (unit[0].Statement.AfterRollout && !rolledOut)
            {
                await CompareVersions();
                rolledOut = true;
            }
            if (unit.Any(s => s.Index > 0 && s.Index == cutAt)) await Cut(unit);
            var fine = NeedsAutocommit(unit[0].Statement) ? await PlayAlone(unit[0]) : await PlayTransaction(unit);
            if (!fine) return;
            if (unit[0].Statement.AfterRollout && Result.Steps.Count > 0)
                Result.Steps[^1].HidesNewWrites = await OldMissesNewWrites();
        }
        if (!rolledOut) await CompareVersions();
    }

    async Task<bool> PlayTransaction(List<(MigrationStatement Statement, int Index)> unit)
    {
        await migration.Run("BEGIN", ct);
        Step? step = null;
        try
        {
            foreach (var (statement, index) in unit)
            {
                if (statement.IsSetting) { await Set(statement.Sql); continue; }
                step = await NewStep(statement, index);
                var before = await Relations();
                var clock = Stopwatch.StartNew();
                await migration.Run(statement.Sql, ct);
                step.Milliseconds = clock.Elapsed.TotalMilliseconds;
                step.Locks = await Locks();
                step.Work = Work(before, await Relations(), step.Locks);
                step.LocksRows = RowWriter().IsMatch(statement.Sql) && step.Work.Any(w => w.Written > 0);
                step.Blocked = await Blocked(statement.AfterRollout);
                step.Old = await Try(oldQueries, inTransaction: true);
                step.New = await Try(newQueries, inTransaction: true);
            }
            await migration.Run("COMMIT", ct);
            return true;
        }
        catch (PostgresException e)
        {
            if (step is null) throw new InputException($"Migration script: {e.MessageText}");
            step.Error = Describe(e);
            if (e.SqlState == ActiveTransaction && unit[0].Statement.InTransaction)
                step.Error += " Take it out of START TRANSACTION and COMMIT.";
            // Npgsql closes the connection itself when the server ran out of memory or disk.
            if (migration.State == ConnectionState.Open) await migration.Run("ROLLBACK", ct);
            return false;
        }
    }

    /// <summary>Statements that commit by themselves. An open transaction holds them still long enough to look at them.</summary>
    async Task<bool> PlayAlone((MigrationStatement Statement, int Index) item)
    {
        var step = await NewStep(item.Statement, item.Index);
        step.Concurrent = IsConcurrent(item.Statement.Sql);
        var start = await NextTransactionId();
        var clock = Stopwatch.StartNew();
        try
        {
            // A short lock_timeout would make the pause itself cancel the statement.
            if (step.LockTimeoutSeconds is 0 or >= 1)
            {
                await using var paused = await Pause(item.Statement.Sql, step.Concurrent);
                if (paused.Waiting)
                {
                    step.Locks = await Locks();
                    step.Blocked = await Blocked(item.Statement.AfterRollout);
                }
                await blocker.Run("ROLLBACK", ct);
                await paused.Work;
            }
            else await migration.Run(item.Statement.Sql, ct);
        }
        catch (PostgresException e)
        {
            step.Error = Describe(e);
            var invalid = await InvalidIndexes();
            if (invalid.Count > 0) step.Error += $" It leaves the INVALID index {string.Join(", ", invalid)} behind.";
            return false;
        }
        step.Milliseconds = clock.Elapsed.TotalMilliseconds;
        if (step.Concurrent) step.Work = await IndexedTables(item.Statement.Sql);
        else (step.Work, step.BatchRows) = await Batches(start);
        await InRolledBack(async () =>
        {
            step.Old = await Try(oldQueries, inTransaction: true);
            step.New = await Try(newQueries, inTransaction: true);
        });
        return true;
    }

    /// <summary>Kills the connection inside the chosen step, looks at what is left, cleans up. The caller then runs the unit again.</summary>
    async Task Cut(List<(MigrationStatement Statement, int Index)> unit)
    {
        var shape = await Shape();
        var start = await NextTransactionId();
        var replay = settings.ToList();
        try
        {
            if (NeedsAutocommit(unit[0].Statement))
            {
                await using var paused = await Pause(unit[0].Statement.Sql, IsConcurrent(unit[0].Statement.Sql));
                await Kill();
                try { await paused.Work; }
                catch (NpgsqlException) { }
                await blocker.Run("ROLLBACK", ct);
            }
            else
            {
                await migration.Run("BEGIN", ct);
                foreach (var (statement, index) in unit)
                {
                    await migration.Run(statement.Sql, ct);
                    if (index == cutAt) break;
                }
                await Kill();
            }
        }
        catch (PostgresException)
        {
            // The step fails without any cut; playing it reports why.
            await migration.Run("ROLLBACK", ct);
            return;
        }

        migration = await db.Guest(ct);
        foreach (var s in replay) await migration.Run(s, ct);

        var now = await Shape();
        var left = now.Except(shape).Select(x => "Added: " + x).Concat(shape.Except(now).Select(x => "Gone: " + x)).ToList();
        foreach (var w in (await Batches(start)).Work.Where(w => w.Written > 0))
            left.Add($"Changed: {w.Written:N0} of {w.RehearsalRows:N0} rehearsal rows in {w.Table}");

        List<QueryResult> running = [];
        await InRolledBack(async () =>
            running = await Try(unit[0].Statement.AfterRollout ? newQueries : oldQueries, inTransaction: true));

        var recovery = new List<string>();
        foreach (var name in await InvalidIndexes())
        {
            var sql = $"DROP INDEX CONCURRENTLY {Sql.Quote(name)};";
            await migration.Run(sql, ct);
            recovery.Add(sql);
        }
        recovery.AddRange(replay.TakeLast(1).Select(s => s + ";"));
        recovery.Add($"-- run the script again from step {unit.First(s => s.Index > 0).Index}");
        Result.Cut = new(cutAt!.Value, left, running, recovery, false);
    }

    async Task Kill()
    {
        await watcher.Run($"SELECT pg_terminate_backend({migration.ProcessID}, 5000)", ct);
    }

    sealed class Paused(Task work, bool waiting) : IAsyncDisposable
    {
        public Task Work => work;
        public bool Waiting => waiting;

        public async ValueTask DisposeAsync()
        {
            try { await work; }
            catch (Exception e) when (e is NpgsqlException or OperationCanceledException) { }
        }
    }

    async Task<Paused> Pause(string sql, bool concurrent)
    {
        await blocker.Run("BEGIN", ct);
        var names = (await CurrentTables()).Where(t => known.ContainsKey(t.Oid)).Select(t => Sql.Quote(t.Name)).ToList();
        if (concurrent) await blocker.Run($"LOCK TABLE {string.Join(", ", names)} IN ROW EXCLUSIVE MODE", ct);
        else foreach (var name in names) await blocker.Run($"SELECT 1 FROM {name} ORDER BY ctid DESC LIMIT 1 FOR UPDATE", ct);

        var work = migration.Run(sql, ct);
        while (!work.IsCompleted)
        {
            if (await watcher.Scalar<bool>($"SELECT EXISTS (SELECT FROM pg_locks WHERE pid = {migration.ProcessID} AND NOT granted)", ct))
                return new(work, true);
            await Task.Delay(5, ct);
        }
        return new(work, false);
    }

    async Task<Step> NewStep(MigrationStatement s, int index)
    {
        var step = new Step
        {
            Index = index, Unit = s.Unit, InTransaction = s.InTransaction, AfterRollout = s.AfterRollout, Sql = s.Sql, Why = s.Comment,
            LockTimeoutSeconds = await migration.Scalar<long>("SELECT setting::bigint FROM pg_settings WHERE name = 'lock_timeout'", ct) / 1000.0,
        };
        Result.Steps.Add(step);
        return step;
    }

    async Task Set(string sql)
    {
        await migration.Run(sql, ct);
        settings.Add(sql);
    }

    static bool IsConcurrent(string sql) => ConcurrentIndex().IsMatch(sql);

    static bool NeedsAutocommit(MigrationStatement s) =>
        !s.InTransaction && (IsConcurrent(s.Sql) || (SqlScript.Starts(s.Sql, "DO") && CommitInside().IsMatch(s.Sql)));

    // ---- What PostgreSQL says about the step ----

    Task<List<(uint Oid, string Name)>> CurrentTables() => watcher.List(
        "SELECT oid, relname::text FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'p') ORDER BY oid",
        r => (r.GetFieldValue<uint>(0), r.GetString(1)), ct);

    Task<List<Relation>> Relations() => migration.List("""
        SELECT c.oid, c.relname::text, c.relkind IN ('i', 'I'), coalesce(pg_catalog.pg_relation_filenode(c.oid), 0::oid), coalesce(i.indrelid, 0::oid),
               coalesce(s.seq_tup_read, 0)::bigint, coalesce(s.n_tup_ins + s.n_tup_upd + s.n_tup_del, 0)::bigint
        FROM pg_catalog.pg_class c
        LEFT JOIN pg_catalog.pg_index i ON i.indexrelid = c.oid
        LEFT JOIN pg_catalog.pg_stat_xact_user_tables s ON s.relid = c.oid
        WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p', 'i', 'I')
        """, r => new Relation(r.GetFieldValue<uint>(0), r.GetString(1), r.GetBoolean(2), r.GetFieldValue<uint>(3),
            r.GetFieldValue<uint>(4), r.GetInt64(5), r.GetInt64(6)), ct);

    List<TableWork> Work(List<Relation> before, List<Relation> after, List<SeenLock> locks)
    {
        var old = before.ToDictionary(r => r.Oid);
        var result = new List<TableWork>();
        foreach (var (oid, table) in known)
        {
            var now = after.FirstOrDefault(r => r.Oid == oid);
            if (now is null) continue;
            var was = old[oid];
            var rewritten = now.File != was.File;
            var indexed = after.Any(r => r.IsIndex && r.IndexOf == oid && r.File != 0 && old.GetValueOrDefault(r.Oid)?.File != r.File);
            var written = rewritten || indexed ? table.Rows : now.Written - was.Written;
            var read = now.Read - was.Read;
            if (written > 0 || read > 0 || rewritten || locks.Any(l => l.Table == table.Name))
                result.Add(new(table.Name, table.Rows, read, written, rewritten));
        }
        return result;
    }

    async Task<List<SeenLock>> Locks()
    {
        string[] order = ["RowShareLock", "RowExclusiveLock", "ShareUpdateExclusiveLock", "ShareLock", "ShareRowExclusiveLock", "ExclusiveLock", "AccessExclusiveLock"];
        var seen = await watcher.List($"""
            SELECT relation, mode FROM pg_locks
            WHERE pid = {migration.ProcessID} AND granted AND locktype = 'relation'
            """, r => (Oid: r.GetFieldValue<uint>(0), Mode: r.GetString(1)), ct);
        return seen.Where(l => known.ContainsKey(l.Oid) && order.Contains(l.Mode))
            .GroupBy(l => l.Oid)
            .Select(g => new SeenLock(known[g.Key].Name, g.MaxBy(l => Array.IndexOf(order, l.Mode)).Mode))
            .ToList();
    }

    /// <summary>The running version tries its own queries from a second connection while the step still holds its locks.</summary>
    async Task<List<string>> Blocked(bool afterRollout)
    {
        var blocked = new List<string>();
        foreach (var q in afterRollout ? newQueries : oldQueries)
        {
            await app.Run("BEGIN", ct);
            try { await app.Run(q.Sql, ct); }
            catch (PostgresException e) when (e.SqlState == LockNotAvailable) { blocked.Add(q.Name); }
            catch (PostgresException) { }
            await app.Run("ROLLBACK", ct);
        }
        return blocked;
    }

    Task<long> NextTransactionId() => watcher.Scalar<long>("SELECT pg_snapshot_xmax(pg_current_snapshot())::text::bigint", ct);

    /// <summary>Counts the rows each transaction left behind, so a batch size is measured and not believed.</summary>
    async Task<(List<TableWork> Work, long Largest)> Batches(long start)
    {
        var work = new List<TableWork>();
        long largest = 0;
        foreach (var (oid, name) in await CurrentTables())
        {
            if (!known.TryGetValue(oid, out var table)) continue;
            var (sum, max) = (await watcher.List($"""
                SELECT coalesce(sum(n), 0)::bigint, coalesce(max(n), 0)::bigint
                FROM (SELECT count(*) AS n FROM {Sql.Quote(name)} WHERE xmin::text::bigint >= {start} GROUP BY xmin::text) t
                """, r => (r.GetInt64(0), r.GetInt64(1)), ct))[0];
            if (sum == 0) continue;
            work.Add(new(table.Name, table.Rows, 0, sum, false));
            // One batch that covered the whole rehearsal table says nothing about its size in production.
            if (max >= table.Rows) max = Math.Max(max, options.Rows.GetValueOrDefault(table.Name));
            largest = Math.Max(largest, max);
        }
        return (work, largest);
    }

    async Task<List<TableWork>> IndexedTables(string sql)
    {
        if (!SqlScript.Starts(sql, "CREATE")) return [];
        var tables = await watcher.List("SELECT indrelid FROM pg_index WHERE indexrelid >= 16384 ORDER BY indexrelid DESC LIMIT 1", r => r.GetFieldValue<uint>(0), ct);
        return tables.Where(known.ContainsKey).Select(t => new TableWork(known[t].Name, known[t].Rows, known[t].Rows, known[t].Rows, false)).ToList();
    }

    Task<List<string>> InvalidIndexes() => watcher.List(
        "SELECT c.relname::text FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid WHERE NOT i.indisvalid AND c.relnamespace = 'public'::regnamespace",
        r => r.GetString(0), ct);

    Task<List<string>> Shape() => watcher.List("""
        SELECT 'column ' || table_name || '.' || column_name || ' ' || data_type || CASE is_nullable WHEN 'NO' THEN ' NOT NULL' ELSE '' END
        FROM information_schema.columns WHERE table_schema = 'public'
        UNION ALL
        SELECT CASE WHEN i.indisvalid THEN 'index ' ELSE 'INVALID index ' END || c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
        WHERE c.relnamespace = 'public'::regnamespace
        UNION ALL
        SELECT 'constraint ' || conname || CASE WHEN convalidated THEN '' ELSE ' NOT VALID' END FROM pg_constraint
        WHERE connamespace = 'public'::regnamespace
        UNION ALL
        SELECT 'trigger ' || tgname FROM pg_trigger WHERE NOT tgisinternal
        """, r => r.GetString(0), ct);

    // ---- The two versions ----

    async Task InRolledBack(Func<Task> work)
    {
        await migration.Run("BEGIN", ct);
        await work();
        await migration.Run("ROLLBACK", ct);
    }

    async Task<List<QueryResult>> Try(List<NamedQuery> queries, bool inTransaction = false)
    {
        var results = new List<QueryResult>();
        if (!inTransaction)
        {
            await InRolledBack(async () => results = await Try(queries, true));
            return results;
        }
        foreach (var q in queries) results.Add((await Execute(q)).Result);
        return results;
    }

    async Task<Dictionary<string, Read>> ReadAll(List<NamedQuery> queries)
    {
        var reads = new Dictionary<string, Read>();
        foreach (var q in queries.Where(q => q.IsRead)) reads[q.Name] = await Execute(q);
        return reads;
    }

    async Task<Read> Execute(NamedQuery q, bool keep = false)
    {
        await migration.Run("SAVEPOINT query", ct);
        var rows = new List<Dictionary<string, string?>>();
        QueryResult result = new(q.Name, true, null);
        try
        {
            if (q.IsRead)
                foreach (var json in await migration.List($"SELECT pg_catalog.left(pg_catalog.to_jsonb(q)::text, 8000) FROM (\n{q.Sql}\n) q LIMIT 20", r => r.GetString(0), ct))
                    rows.Add(ParseRow(json));
            else await migration.Run(q.Sql, ct);
        }
        catch (PostgresException e) when (migration.State != ConnectionState.Open)
        {
            throw new InputException($"The query '{q.Name}' needs more than the scratch database allows: {e.MessageText}.");
        }
        catch (PostgresException e) { result = new(q.Name, false, Describe(e)); }
        catch (JsonException) { result = new(q.Name, false, "A row is too wide to compare. Select fewer columns."); }
        if (!keep || !result.Ok) await migration.Run("ROLLBACK TO SAVEPOINT query", ct);
        return new(result, rows);
    }

    static Dictionary<string, string?> ParseRow(string json) =>
        JsonDocument.Parse(json).RootElement.EnumerateObject()
            .ToDictionary(p => p.Name, p => p.Value.ValueKind == JsonValueKind.Null ? null : p.Value.ToString());

    /// <summary>Each version writes once; then both versions read, and their answers must agree.</summary>
    async Task CompareVersions()
    {
        await migration.Run("BEGIN", ct);
        if (options.Mode == Options.Window)
        {
            // Nobody writes during the window, so the only question is whether old values survived it.
            Compare(null, null, firstReads, await ReadAll(newQueries), valuesOnly: true);
        }
        else
        {
            Compare(null, null, await ReadAll(oldQueries), await ReadAll(newQueries));
            foreach (var (version, queries) in new[] { (oldVersion, oldQueries), (newVersion, newQueries) })
                foreach (var write in queries.Where(q => !q.IsRead))
                {
                    await migration.Run("SAVEPOINT writer", ct);
                    if ((await Execute(write, keep: true)).Result.Ok)
                        Compare(write.Name, version, await ReadAll(oldQueries), await ReadAll(newQueries));
                    await migration.Run("ROLLBACK TO SAVEPOINT writer", ct);
                }
        }
        await migration.Run("ROLLBACK", ct);
        Result.Compared = compared.Count;
        Result.NotCompared = [.. oldQueries.Where(q => q.IsRead && !compared.Contains(q.Name) && !broken.Contains(q.Name)).Select(q => q.Name)];
        Result.HidesNewWrites = await OldMissesNewWrites();
    }

    /// <summary>Going back is only safe while the old version sees what the new version has written.</summary>
    async Task<bool> OldMissesNewWrites()
    {
        var missed = false;
        await InRolledBack(async () =>
        {
            foreach (var write in newQueries.Where(q => !q.IsRead))
            {
                await migration.Run("SAVEPOINT writer", ct);
                if ((await Execute(write, keep: true)).Result.Ok)
                    missed |= Differences(await ReadAll(oldQueries), await ReadAll(newQueries), valuesOnly: false).Any();
                await migration.Run("ROLLBACK TO SAVEPOINT writer", ct);
            }
        });
        return missed;
    }

    void Compare(string? write, string? by, Dictionary<string, Read> old, Dictionary<string, Read> @new, bool valuesOnly = false)
    {
        foreach (var (name, a) in old)
        {
            if (!@new.TryGetValue(name, out var b)) continue;
            if (!a.Result.Ok || !b.Result.Ok) broken.Add(name);
            // Two empty answers, or answers without a common column, agree on nothing.
            else if (a.Rows.Count != b.Rows.Count || (a.Rows.Count > 0 && a.Rows[0].Keys.Any(b.Rows[0].ContainsKey))) compared.Add(name);
        }
        Result.Mismatches.AddRange(Differences(old, @new, valuesOnly).Select(m => m with { Write = write, WrittenBy = by }));
    }

    static IEnumerable<Mismatch> Differences(Dictionary<string, Read> old, Dictionary<string, Read> @new, bool valuesOnly)
    {
        foreach (var (name, a) in old)
        {
            if (!@new.TryGetValue(name, out var b) || !a.Result.Ok || !b.Result.Ok) continue;
            if (a.Rows.Count != b.Rows.Count)
            {
                yield return new(null, null, name, "number of rows", a.Rows.Count.ToString(), b.Rows.Count.ToString());
                continue;
            }
            var different = a.Rows.Zip(b.Rows)
                .SelectMany(p => p.First.Where(c => p.Second.TryGetValue(c.Key, out var v) && v != c.Value && !(valuesOnly && c.Value is null))
                    .Select(c => new Mismatch(null, null, name, c.Key, c.Value, p.Second[c.Key])))
                .FirstOrDefault();
            if (different is not null) yield return different;
        }
    }

    static string Describe(PostgresException e) =>
        $"{e.MessageText.TrimEnd('.')}. (PostgreSQL error {e.SqlState})";

    [GeneratedRegex(@"^\s*(CREATE\s+(UNIQUE\s+)?|DROP\s+)INDEX\s+CONCURRENTLY\b", RegexOptions.IgnoreCase)]
    private static partial Regex ConcurrentIndex();

    [GeneratedRegex(@"^(UPDATE|DELETE)\b|^WITH\b.*\b(UPDATE|DELETE)\b", RegexOptions.IgnoreCase | RegexOptions.Singleline)]
    private static partial Regex RowWriter();

    [GeneratedRegex(@"\bCOMMIT\b", RegexOptions.IgnoreCase)]
    private static partial Regex CommitInside();
}
