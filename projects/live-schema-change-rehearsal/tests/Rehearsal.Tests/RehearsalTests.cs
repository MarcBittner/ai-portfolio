using Rehearsal.Api;

namespace Rehearsal.Tests;

public class Server
{
    public static readonly string Url = Environment.GetEnvironmentVariable("DATABASE_URL")
        ?? throw new InvalidOperationException("Set DATABASE_URL to a PostgreSQL superuser, for example postgres://postgres:postgres@127.0.0.1:5432/app");

    public ScratchServer Scratch { get; } = Open();

    static ScratchServer Open()
    {
        AppContext.SetSwitch("Npgsql.EnableSqlRewriting", false);
        return new(Url, TimeSpan.FromMinutes(3));
    }
}

[CollectionDefinition("postgres")]
public class PostgresCollection : ICollectionFixture<Server>;

/// <summary>Plays the samples against a real PostgreSQL.</summary>
[Collection("postgres")]
public class RehearsalTests(Server server)
{
    static (Release Release, Options Options) Sample(string id)
    {
        var s = Samples.All.Single(s => s.Id == id);
        return (s.Release, new Options { Rows = s.Rows });
    }

    Task<Result> Run(Release r, Options o, int? cut = null) => new Rehearser(server.Scratch).Run(r, o, cut, default);

    Task<Plan> Plan(Release r, Options o) => new Planner(server.Scratch).Build(r, o, default);

    static string[] Kinds(Result r) => [.. r.Findings.Select(f => f.Kind)];

    [Fact]
    public async Task A_rename_with_an_index_in_one_transaction_stops_everyone()
    {
        var (release, options) = Sample("owner-rename");
        var r = await Run(release, options);
        Assert.Equal(["blocked", "queue", "old_breaks"], Kinds(r));
        // index: 4.2M / 50,000 = 84 s; foreign key: (4.2M + 1,800) / 1M = 4.2018 s
        Assert.Equal(88.2018, r.WorstBlockSeconds, 3);
        Assert.Equal(5, r.Steps[0].Blocked.Count);
        Assert.Contains(new("service_requests", "AccessExclusiveLock"), r.Steps[0].Locks);
        Assert.Equal(1, r.NoWayBackAt);
        Assert.Contains("assigned_to", r.Findings[2].Detail);
    }

    [Theory]
    [InlineData("owner-rename")]
    [InlineData("channel-required")]
    [InlineData("owner-copy")]
    public async Task The_safe_plan_passes_the_same_rehearsal(string id)
    {
        var (release, options) = Sample(id);
        var plan = await Plan(release, options);
        Assert.Empty(plan.Notes);
        var r = await Run(release with { Migration = plan.Script }, options);
        Assert.True(r.Ship, string.Join("\n", r.Findings.Select(f => f.Title + ": " + f.Detail)));
        Assert.All(r.Steps.Where(s => !s.AfterRollout), s => Assert.All(s.Old, q => Assert.True(q.Ok)));
        Assert.InRange(r.WorstBlockSeconds, 0, 0.1001);
    }

    [Fact]
    public async Task The_old_version_sends_null_itself_so_a_default_does_not_save_it()
    {
        var (release, options) = Sample("channel-required");
        var r = await Run(release, options);
        var f = r.Findings.Single(f => f.Kind == "old_breaks");
        Assert.Equal(2, f.Step);
        Assert.Contains("File a request", f.Detail);
        // 13,334 of 20,000 rows are NULL: 2,800,140 rows / 50,000 = 56.0 s, then one read of 4.2M = 4.2 s
        Assert.Equal(60.2, r.WorstBlockSeconds, 1);
    }

    [Fact]
    public async Task A_copied_column_without_a_trigger_loses_writes_and_raises_no_error()
    {
        var (release, options) = Sample("owner-copy");
        var r = await Run(release, options);
        Assert.Equal(["lost"], Kinds(r));
        Assert.All(r.Steps[^1].Old.Concat(r.Steps[^1].New), q => Assert.True(q.Ok));
        Assert.DoesNotContain(r.Mismatches, m => m.Write is null);
        Assert.Contains(r.Mismatches, m => m is { Write: "Reassign a request", WrittenBy: "4.6", OldValue: "crew-9@example.org", NewValue: "crew-1@example.org" });
        Assert.Equal(5000, r.Steps[1].BatchRows);
        Assert.True(r.HidesNewWrites);
    }

    [Fact]
    public async Task Forgetting_the_backfill_is_seen_before_anyone_writes()
    {
        var (release, options) = Sample("owner-copy");
        release = release with { Migration = "SET lock_timeout = '1s'; ALTER TABLE service_requests ADD owner_email varchar(200);" };
        Assert.Contains((await Run(release, options)).Mismatches, m => m.Write is null && m.NewValue is null);
        Assert.Contains((await Run(release, options with { Mode = Options.Window })).Findings, f => f.Kind == "lost");
    }

    [Fact]
    public async Task A_careful_release_passes()
    {
        var (release, options) = Sample("closed-date");
        var r = await Run(release, options);
        Assert.True(r.Ship);
        Assert.Null(r.NoWayBackAt);
        Assert.Equal([new("service_requests", "ShareUpdateExclusiveLock")], r.Steps[2].Locks);
        Assert.Empty(r.Steps[2].Blocked);
        Assert.False(r.HidesNewWrites);
        Assert.Equal(["Crew queue"], r.NotCompared); // 4.9 has no read of that name
    }

    [Fact]
    public async Task In_a_maintenance_window_the_plain_rename_is_fine()
    {
        var (release, options) = Sample("owner-rename");
        Assert.True((await Run(release, options with { Mode = Options.Window, WindowMinutes = 30 })).Ship);
        Assert.Equal(["window"], Kinds(await Run(release, options with { Mode = Options.Window, WindowMinutes = 1 })));
    }

    [Fact]
    public async Task A_cut_during_a_concurrent_index_leaves_it_invalid_and_the_recovery_works()
    {
        var (release, options) = Sample("closed-date");
        var r = await Run(release, options, cut: 3);
        Assert.Contains("Added: INVALID index IX_service_requests_status_opened_on", r.Cut!.LeftBehind);
        Assert.Equal("DROP INDEX CONCURRENTLY \"IX_service_requests_status_opened_on\";", r.Cut.Recovery[0]);
        Assert.All(r.Cut.Running, q => Assert.True(q.Ok));
        Assert.True(r.Cut.Recovered);
        Assert.True(r.Ship);
    }

    [Fact]
    public async Task A_cut_during_a_backfill_keeps_the_finished_batches()
    {
        var (release, options) = Sample("owner-copy");
        var r = await Run(release, options, cut: 2);
        Assert.Equal(["Changed: 15,000 of 20,000 rehearsal rows in service_requests"], r.Cut!.LeftBehind);
        Assert.True(r.Cut.Recovered);
        Assert.DoesNotContain(r.Mismatches, m => m.Write is null);
    }

    [Fact]
    public async Task The_way_back_ends_when_the_trigger_goes_and_not_when_the_column_goes()
    {
        // Steps 11 and 12 drop the trigger and the old column. After 11 every 4.6 query still runs,
        // but what 4.7 writes no longer reaches the column 4.6 reads.
        var (release, options) = Sample("owner-rename");
        var r = await Run(release with { Migration = (await Plan(release, options)).Script }, options);
        Assert.Contains("DROP TRIGGER", r.Steps[10].Sql);
        Assert.All(r.Steps[10].Old, q => Assert.True(q.Ok));
        Assert.Equal(11, r.NoWayBackAt);
    }

    [Fact]
    public async Task Versions_that_were_never_compared_do_not_get_a_yes()
    {
        var (release, options) = Sample("owner-copy");
        var r = await Run(release with { NewQueries = release.NewQueries.Replace("-- ", "-- New ") }, options);
        Assert.Equal(["not_proven"], Kinds(r));
    }

    [Fact]
    public async Task A_cut_at_a_step_that_fails_anyway_reports_the_step()
    {
        var (release, options) = Sample("closed-date");
        var r = await Run(release with { Migration = "BEGIN; ALTER TABLE sites ADD a int; ALTER TABLE nope ADD b int; COMMIT;" }, options, cut: 2);
        Assert.Contains("nope", r.Steps[1].Error);
    }

    [Theory]
    [InlineData("UPDATE service_requests SET status = 'open' WHERE id > 100 AND id <= 19000;")]
    [InlineData("DELETE FROM service_requests WHERE id > 100 AND id <= 19000;")]
    public async Task One_big_write_locks_its_rows_even_when_no_sample_query_touches_them(string sql)
    {
        var (release, options) = Sample("closed-date");
        release = release with { NewQueries = release.OldQueries, Migration = sql };
        var r = await Run(release, options);
        Assert.Equal(["blocked"], Kinds(r));
        // 18,900 of 20,000 rows: 3,969,000 in production / 50,000 = 79.38 s
        Assert.Equal(79.38, r.WorstBlockSeconds, 2);
    }

    [Fact]
    public async Task A_cut_inside_a_transaction_leaves_nothing()
    {
        var (release, options) = Sample("owner-rename");
        var r = await Run(release, options, cut: 3);
        Assert.Empty(r.Cut!.LeftBehind);
        Assert.All(r.Cut.Running, q => Assert.True(q.Ok));
        Assert.True(r.Cut.Recovered);
    }

    [Fact]
    public async Task Every_step_of_the_safe_plan_survives_a_cut()
    {
        var (release, options) = Sample("owner-rename");
        release = release with { Migration = (await Plan(release, options)).Script };
        var steps = (await Run(release, options)).Steps.Count;
        for (var i = 1; i <= steps; i++)
        {
            var r = await Run(release, options, cut: i);
            Assert.True(r.Cut!.Recovered, $"step {i}");
            Assert.All(r.Cut.Running, q => Assert.True(q.Ok, $"step {i}: {q.Query} {q.Error}"));
            Assert.True(r.Ship, $"step {i}");
        }
    }

    [Fact]
    public async Task A_concurrent_index_inside_a_transaction_is_an_error()
    {
        var (release, options) = Sample("closed-date");
        var r = await Run(release with { Migration = "BEGIN; CREATE INDEX CONCURRENTLY i ON sites (name); COMMIT;" }, options);
        Assert.Equal("error", r.Findings[0].Kind);
        Assert.Contains("25001", r.Steps[0].Error);
    }

    [Theory]
    [InlineData("ALTER TABLE service_requests ALTER COLUMN site_id TYPE bigint;", "Needs a person")]
    [InlineData("ALTER TABLE service_requests ADD code int NOT NULL;", "contains null values")]
    [InlineData("ALTER TABLE service_requests RENAME COLUMN id TO request_id;", "constraint")]
    public async Task The_planner_says_when_it_has_no_answer(string sql, string note)
    {
        var (release, options) = Sample("closed-date");
        var plan = await Plan(release with { Migration = sql }, options);
        Assert.Contains(plan.Notes, n => n.Contains(note));
    }

    [Theory]
    [InlineData("ALTER TABLE service_requests ADD token uuid NOT NULL DEFAULT gen_random_uuid();")]
    [InlineData("ALTER TABLE service_requests ADD CONSTRAINT uq UNIQUE (title), ADD CONSTRAINT ck CHECK (site_id > 0);")]
    [InlineData("ALTER TABLE sites RENAME TO buildings;")]
    [InlineData("CREATE INDEX i ON sites (name);")]
    public async Task Other_known_patterns_also_pass(string sql)
    {
        var (release, options) = Sample("closed-date");
        release = release with { NewQueries = release.OldQueries };
        var plan = await Plan(release with { Migration = sql }, options);
        var r = await Run(release with { Migration = plan.Script }, options);
        Assert.True(r.Ship, plan.Script + string.Join("\n", r.Findings.Select(f => f.Title + ": " + f.Detail)));
    }

    [Fact]
    public async Task Dropping_a_required_column_waits_for_the_old_version_to_go()
    {
        var (release, options) = Sample("closed-date");
        release = release with
        {
            NewQueries = "-- Open a request\nSELECT id, title FROM service_requests WHERE id = 1;\n-- File a request\nINSERT INTO service_requests (site_id, title) VALUES (1, 'x');",
            Migration = "ALTER TABLE service_requests DROP COLUMN opened_on;",
        };
        Assert.Contains("old_breaks", Kinds(await Run(release, options)));
        var r = await Run(release with { Migration = (await Plan(release, options)).Script }, options);
        Assert.True(r.Ship);
        Assert.Equal(2, r.NoWayBackAt);
    }

    [Theory]
    [InlineData("DO $$ BEGIN EXECUTE 'COPY sites TO PROGRAM ''id'''; END $$;", "permission denied")]
    [InlineData("DO $$ BEGIN PERFORM pg_read_file('/etc/passwd'); END $$;", "permission denied")]
    [InlineData("DO $$ BEGIN EXECUTE 'CREATE ROLE x SUPERUSER'; END $$;", "permission denied")]
    [InlineData("DO $$ BEGIN PERFORM pg_terminate_backend(1); END $$;", "permission denied")]
    public async Task A_script_cannot_leave_its_scratch_database(string sql, string error)
    {
        var (release, options) = Sample("closed-date");
        Assert.Contains(error, (await Run(release with { Migration = sql }, options)).Steps[0].Error);
    }

    [Fact]
    public async Task Wrong_input_is_named()
    {
        var (release, options) = Sample("closed-date");
        async Task<string> Message(Release r) => (await Assert.ThrowsAsync<InputException>(() => Run(r, options))).Message;
        Assert.Contains("statement 1", await Message(release with { Tables = "CREATE TABLE a (x nonsense);" }));
        Assert.Contains("already fails", await Message(release with { OldQueries = "-- Q\nSELECT nope FROM sites;" }));
        Assert.Contains("no step 9", (await Assert.ThrowsAsync<InputException>(() => Run(release, options, 9))).Message);
    }
}
