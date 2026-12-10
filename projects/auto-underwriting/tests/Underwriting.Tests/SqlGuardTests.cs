using System.Data;
using Microsoft.Data.SqlClient;
using Underwriting.Api;

namespace Underwriting.Tests;

[Collection("sql")]
public class SqlGuardTests
{
    static readonly DateTimeOffset Now = Samples.Now;
    static readonly TimeSpan Lease = TimeSpan.FromMinutes(5);
    const string Hash = "'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa'";

    static RuleInputs Thin => Samples.Clean with { CreditScore = null, TradelineCount = 1 };
    static RuleInputs Declined => Samples.Clean with { MonthlyDebtCents = 600_000 };

    static NewApplication Application(string key, RuleInputs? inputs = null)
    {
        var i = inputs ?? Samples.Clean;
        var result = Samples.Evaluate(i);
        var routed = result.Outcome == Outcome.Refer ? new NewCase(result.Exception!.Value, false, ["CREDIT_SCORE"], Now.AddHours(24)) : null;
        return new NewApplication(key, "hash-1", new Applicant("Test Applicant", "0001", new string('a', 64)), Samples.Loan,
            new DecisionRecord(i, [], Samples.Rules.Version, result, Now), routed, Now);
    }

    static async Task<SqlStore?> Fresh(int cap = MemoryStore.DefaultCap)
    {
        if (Sql.Conn is null) return null;
        await Sql.EnsureReady();
        var store = new SqlStore(Sql.Conn, cap);
        await store.Reset();
        return store;
    }

    static async Task<SqlConnection> Open(string? connectionString = null)
    {
        var c = new SqlConnection(connectionString ?? Sql.Conn);
        await c.OpenAsync();
        return c;
    }

    static async Task Exec(SqlConnection c, string sql)
    {
        await using var cmd = new SqlCommand(sql, c);
        await cmd.ExecuteNonQueryAsync();
    }

    static async Task<T> Scalar<T>(SqlConnection c, string sql)
    {
        await using var cmd = new SqlCommand(sql, c);
        return (T)(await cmd.ExecuteScalarAsync())!;
    }

    static async Task<SqlException> Refused(SqlConnection c, string sql) =>
        await Assert.ThrowsAsync<SqlException>(() => Exec(c, sql));

    [Fact]
    public void Ci_runs_the_sql_server_tests_instead_of_silently_skipping_them()
    {
        if (Environment.GetEnvironmentVariable("CI") == "true") Assert.NotNull(Sql.Conn);
    }

    [Theory]
    [InlineData("UPDATE uw.Application SET ResultJson = ResultJson")]
    [InlineData("DELETE FROM uw.Application")]
    [InlineData("UPDATE uw.Audit SET Detail = N'rewritten'")]
    [InlineData("DELETE FROM uw.Audit")]
    [InlineData("DELETE FROM uw.ReviewCase")]
    [InlineData("UPDATE uw.RuleSet SET EffectiveFrom = SYSDATETIMEOFFSET()")]
    [InlineData("UPDATE uw.[Rule] SET DeclineBound = 0")]
    [InlineData("DELETE FROM uw.[Rule]")]
    [InlineData("INSERT uw.[Rule] VALUES (1, 'EXTRA', N'x', 'CreditScore', 'AtLeast', 1, NULL, NULL, NULL, 'CREDIT_SCORE', 99)")]
    [InlineData("UPDATE uw.RiskTier SET AprMinBps = 0")]
    [InlineData("DELETE FROM uw.RiskTier")]
    [InlineData("INSERT uw.RiskTier VALUES (1, 'Z', 0, 0, 0)")]
    [InlineData("TRUNCATE TABLE uw.Audit")]
    [InlineData("TRUNCATE TABLE uw.ReviewCase")]
    [InlineData("TRUNCATE TABLE uw.Application")]
    [InlineData("TRUNCATE TABLE uw.RuleSet")]
    [InlineData("TRUNCATE TABLE uw.[Rule]")]
    [InlineData("TRUNCATE TABLE uw.RiskTier")]
    public async Task Records_audit_rows_and_published_rules_cannot_be_changed(string sql)
    {
        if (await Fresh() is not { } store) return;
        var saved = await store.Save(Application("g1", Thin));
        await using var c = await Open();
        var error = await Refused(c, sql);
        // 547 and 4712: a foreign key refused the delete or truncate before the trigger could.
        Assert.Contains(error.Number, new[] { 51003, 547, 4712 });
        Assert.NotNull(await store.Application(saved.Application.Id));
        Assert.Equal(3, (await store.Audit(null, 10)).Count);
    }

    [Fact]
    public async Task A_resolved_case_cannot_be_reopened()
    {
        if (await Fresh() is not { } store) return;
        await store.Save(Application("g1", Thin));
        var claimed = (await store.ClaimNext("alex", Now, Lease))!;
        var done = ReviewWorkflow.Act(claimed, new ReviewAction(ReviewActionKind.Approve, "alex", "Verified by phone call", [], "a1"), Now);
        Assert.True(await store.SaveCase(done, claimed.Version, new NewAudit(Now, "alex", AuditActions.Approved, "ok")));
        await using var c = await Open();
        Assert.Equal(51003, (await Refused(c, "UPDATE uw.ReviewCase SET Status = 'Open', ResolvedBy = NULL, ResolvedAt = NULL")).Number);
    }

    [Theory]
    [InlineData("FirstReviewer = N'sam'")]
    [InlineData("FirstReviewer = NULL")]
    [InlineData("RequiresSecondReviewer = 0")]
    [InlineData("Kind = 'PolicyReferral'")]
    public async Task The_parts_of_a_case_that_four_eyes_depends_on_cannot_be_rewritten(string change)
    {
        if (await Fresh() is not { } store) return;
        var id = (await store.Save(Application("g1", Declined))).Application.Id;
        await store.OpenOverride(id, "alex", "Strong compensating factors", Now);
        await using var c = await Open();
        Assert.Equal(51003, (await Refused(c, "UPDATE uw.ReviewCase SET " + change)).Number);
        var unchanged = (await store.Queue(1))[0].Case;
        Assert.Equal(("alex", true, ExceptionKind.DeclineOverride), (unchanged.FirstReviewer, unchanged.RequiresSecondReviewer, unchanged.Kind));
    }

    [Fact]
    public async Task A_reset_while_reviewers_are_working_neither_fails_nor_breaks_their_requests()
    {
        if (await Fresh() is not { } store) return;
        using var stop = new CancellationTokenSource(TimeSpan.FromSeconds(8));
        var submitted = 0;
        async Task Loop(Func<Task> step)
        {
            while (!stop.IsCancellationRequested) await step();
        }
        // StoreBusyException is the intended answer (503, retry) when a loaded machine cannot give up the submit lock in time.
        var work = Enumerable.Range(0, 3).Select(i => Loop(async () =>
        {
            try { await store.Save(Application($"r{i}-{Interlocked.Increment(ref submitted)}", Thin)); }
            catch (StoreBusyException) { }
            await store.ClaimNext("alex" + i, Now, Lease);
            await store.Queue(20);
            await store.Audit(null, 20);
        }));
        var resets = Loop(async () =>
        {
            try { await store.Reset(); }
            catch (StoreBusyException) { }
            await Task.Delay(100);
        });
        await Task.WhenAll(work.Append(resets));
        await store.Reset();
        Assert.Empty(await store.Queue(10));
    }

    [Theory]
    [InlineData("-1, 60, 1, 1", "'0001'", Hash, "'Approve'")]
    [InlineData("1, 60, -1, 1", "'0001'", Hash, "'Approve'")]
    [InlineData("1, 60, 1, -1", "'0001'", Hash, "'Approve'")]
    [InlineData("1, 60, 1, 1", "'12'", Hash, "'Approve'")]
    [InlineData("1, 60, 1, 1", "'0001'", "'short'", "'Approve'")]
    [InlineData("1, 60, 1, 1", "'0001'", Hash, "'Maybe'")]
    public async Task Bad_application_rows_are_refused(string money, string last4, string hash, string outcome)
    {
        if (await Fresh() is null) return;
        await using var c = await Open();
        var error = await Refused(c, $@"
INSERT uw.Application (IdempotencyKey, RequestHash, ApplicantName, SsnLast4, SsnHash, LoanAmountCents, TermMonths, CollateralValueCents,
    StatedMonthlyIncomeCents, SubmittedAt, RuleSetVersion, SystemOutcome, DecidedAt, InputsJson, PullsJson, ResultJson)
VALUES (N'bad', N'h', N'n', {last4}, {hash}, {money}, SYSDATETIMEOFFSET(), 1, {outcome}, SYSDATETIMEOFFSET(), N'{{}}', N'[]', N'{{}}')");
        Assert.Equal(547, error.Number);
    }

    [Theory]
    [InlineData("Status = 'Lost'")]
    [InlineData("Status = 'Approved', ResolvedBy = N'alex', ResolvedAt = SYSDATETIMEOFFSET(), FirstReviewer = N'alex'")]
    [InlineData("Status = 'Approved', ResolvedBy = N'alex', ResolvedAt = SYSDATETIMEOFFSET(), RequiresSecondReviewer = 1")]
    [InlineData("Status = 'Declined'")]
    public async Task Bad_case_states_including_one_person_approving_twice_are_refused(string change)
    {
        if (await Fresh() is not { } store) return;
        await store.Save(Application("g1", Thin));
        await using var c = await Open();
        Assert.Equal(547, (await Refused(c, "UPDATE uw.ReviewCase SET " + change)).Number);
    }

    [Fact]
    public async Task No_column_can_hold_a_full_ssn()
    {
        if (await Fresh() is null) return;
        await using var c = await Open();
        Assert.Equal("SsnHash,SsnLast4", await Scalar<string>(c, @"
SELECT STRING_AGG(name, ',') WITHIN GROUP (ORDER BY name) FROM sys.columns
WHERE OBJECT_SCHEMA_NAME(object_id) = 'uw' AND name LIKE '%ssn%'"));
    }

    [Fact]
    public async Task Concurrent_overrides_open_exactly_one_case()
    {
        if (await Fresh() is not { } store) return;
        var id = (await store.Save(Application("g1", Declined))).Application.Id;
        var attempts = await Task.WhenAll(Enumerable.Range(0, 8).Select(async i =>
        {
            try
            {
                await store.OpenOverride(id, "r" + i, "Strong compensating factors", Now);
                return "opened";
            }
            catch (ReviewRuleException e)
            {
                return e.Code;
            }
        }));
        Assert.Single(attempts, a => a == "opened");
        Assert.Equal(7, attempts.Count(a => a == "override_exists"));
        Assert.Single(await store.Queue(10));
    }

    [Fact]
    public async Task Concurrent_submissions_cannot_exceed_the_cap()
    {
        if (await Fresh(cap: 3) is not { } store) return;
        var saved = await Task.WhenAll(Enumerable.Range(0, 10).Select(async i =>
        {
            try
            {
                await store.Save(Application("cap" + i));
                return true;
            }
            catch (DemoCapException)
            {
                return false;
            }
        }));
        Assert.Equal(3, saved.Count(x => x));
        Assert.Equal(3, (await store.Applications(20)).Count);
    }

    [Fact]
    public async Task A_two_person_case_cannot_be_approved_in_one_write()
    {
        if (await Fresh() is not { } store) return;
        var twoPeople = Application("g1", Thin);
        await store.Save(twoPeople with { Case = twoPeople.Case! with { RequiresSecondReviewer = true } });
        await using var c = await Open();
        var error = await Refused(c, "UPDATE uw.ReviewCase SET Status = 'Approved', FirstReviewer = N'ghost', ResolvedBy = N'alex', ResolvedAt = SYSDATETIMEOFFSET()");
        Assert.Equal(51003, error.Number);
    }

    [Fact]
    public async Task A_submit_that_cannot_get_the_lock_reports_busy()
    {
        if (await Fresh() is not { } store) return;
        await using var c = await Open();
        await Exec(c, "BEGIN TRAN; EXEC sys.sp_getapplock @Resource = N'uw.submit', @LockMode = 'Exclusive';");
        try
        {
            await Assert.ThrowsAsync<StoreBusyException>(() => store.Save(Application("busy1")));
        }
        finally
        {
            await Exec(c, "ROLLBACK");
        }
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task A_dropped_connection_is_retried_and_the_write_happens_once(bool afterTheServerHasIt)
    {
        if (await Fresh() is not { } direct) return;
        await direct.Save(Application("g1", Thin));
        await direct.Save(Application("g2", Thin));
        await using var proxy = new DroppingProxy(new SqlConnectionStringBuilder(Sql.Conn).DataSource);
        var through = new SqlStore(new SqlConnectionStringBuilder(Sql.Conn)
        {
            DataSource = "127.0.0.1," + proxy.Port,
            Encrypt = false,
        }.ConnectionString);
        await through.RuleSets();

        proxy.DropNextCall(afterTheServerHasIt);
        Assert.NotNull(await through.ClaimNext("alex", Now, Lease));

        Assert.True(proxy.Dropped);
        Assert.Single(await direct.Audit(null, 20), e => e.Action == AuditActions.Claimed);
    }

    [Fact]
    public async Task With_no_cap_submissions_are_saved()
    {
        if (await Fresh(cap: int.MaxValue) is not { } store) return;
        await store.Save(Application("n1"));
        await store.Save(Application("n2"));
        Assert.Equal(2, (await store.Applications(10)).Count);
    }

    [Fact]
    public async Task A_key_longer_than_the_column_is_refused_rather_than_truncated()
    {
        if (await Fresh() is not { } store) return;
        await Assert.ThrowsAsync<ArgumentException>(() => store.Save(Application(new string('k', 101))));
    }

    [Fact]
    public async Task Resending_a_claim_after_a_lost_reply_returns_the_same_case()
    {
        if (await Fresh() is not { } store) return;
        await store.Save(Application("g1", Thin));
        await store.Save(Application("g2", Thin));
        await using var c = await Open();
        var token = Guid.NewGuid();
        async Task<long> Claim()
        {
            await using var cmd = new SqlCommand("uw.usp_ClaimNext", c) { CommandType = CommandType.StoredProcedure };
            cmd.Parameters.AddWithValue("@Reviewer", "alex");
            cmd.Parameters.AddWithValue("@Now", Now);
            cmd.Parameters.AddWithValue("@LeaseExpiresAt", Now + Lease);
            cmd.Parameters.AddWithValue("@RequestToken", token);
            return (long)(await cmd.ExecuteScalarAsync())!;
        }
        Assert.Equal(await Claim(), await Claim());
        Assert.Single(await store.Audit(null, 20), e => e.Action == AuditActions.Claimed);
    }

    [Fact]
    public async Task Resending_a_case_save_or_an_override_after_a_lost_reply_succeeds_once()
    {
        if (await Fresh() is not { } store) return;
        await store.Save(Application("g1", Thin));
        var declined = (await store.Save(Application("g2", Declined))).Application.Id;
        var open = (await store.Queue(1))[0].Case;
        await using var c = await Open();
        var save = $@"EXEC uw.usp_SaveCase @Id = {open.Id}, @ExpectedVersion = 1, @Version = 2, @Status = 'Open', @ClaimedBy = N'alex',
@LeaseExpiresAt = '2026-12-09T13:00:00Z', @FirstReviewer = NULL, @ResolvedBy = NULL, @ResolvedAt = NULL, @ReasonCodesJson = N'[]', @LastActionKey = NULL,
@At = '2026-12-09T12:00:00Z', @Actor = N'alex', @Action = 'claimed', @Detail = N'x', @RequestToken = '{Guid.NewGuid()}'";
        Assert.True(await Scalar<bool>(c, save));
        Assert.True(await Scalar<bool>(c, save));
        Assert.Single(await store.Audit(null, 20), e => e.Action == AuditActions.Claimed);

        var request = $@"EXEC uw.usp_OpenOverride @ApplicationId = {declined}, @Reviewer = N'alex', @Reason = N'Strong compensating factors',
@ReasonsJson = N'[]', @Now = '2026-12-09T12:00:00Z', @SlaDueAt = '2026-12-10T12:00:00Z', @RequestToken = '{Guid.NewGuid()}'";
        Assert.Equal(await Scalar<long>(c, request), await Scalar<long>(c, request));
        Assert.Single(await store.Audit(declined, 20), e => e.Action == AuditActions.OverrideRequested);
    }

    [Fact]
    public async Task The_migration_is_idempotent_even_when_instances_start_together()
    {
        if (await Fresh() is not { } store) return;
        await Task.WhenAll(DbBootstrap.Apply(Sql.Conn!), DbBootstrap.Apply(Sql.Conn!), DbBootstrap.Apply(Sql.Conn!));
        var sets = await store.RuleSets();
        Assert.Equal(SeedRuleSets.All.Count, sets.Count);
        Assert.Equal(SeedRuleSets.All.Sum(s => s.Rules.Count), sets.Sum(s => s.Rules.Count));
    }

    [Fact]
    public async Task An_upgrade_restores_missing_objects_and_keeps_data()
    {
        if (await Fresh() is not { } store) return;
        var id = (await store.Save(Application("g1", Thin))).Application.Id;
        await using var c = await Open();
        await Exec(c, "DROP INDEX IX_Audit_Application ON uw.Audit; DROP PROCEDURE uw.usp_Queue; DROP TRIGGER uw.trg_Audit_AppendOnly;");
        await DbBootstrap.Apply(Sql.Conn!);
        Assert.NotNull(await store.Application(id));
        Assert.Single(await store.Queue(10));
        Assert.Equal(3, (await store.Audit(id, 10)).Count);
        Assert.Equal(51003, (await Refused(c, "DELETE FROM uw.Audit")).Number);
    }

    [Fact]
    public async Task The_migration_creates_nothing_outside_schema_uw()
    {
        if (await Fresh() is null) return;
        await using var c = await Open();
        const string outside = "SELECT COUNT(*) FROM sys.objects WHERE is_ms_shipped = 0 AND SCHEMA_NAME(schema_id) <> 'uw'";
        var before = await Scalar<int>(c, outside);
        await DbBootstrap.Apply(Sql.Conn!);
        Assert.Equal(before, await Scalar<int>(c, outside));
    }

    [Fact]
    public async Task An_execute_only_login_can_run_the_application_but_cannot_read_tables_or_reset()
    {
        if (await Fresh() is not { } owner) return;
        await using var admin = await Open();
        var script = await File.ReadAllTextAsync(Path.Combine(ProjectRoot(), "deploy", "sql", "least-privilege.sql"));
        foreach (var batch in script.Split("\nGO", StringSplitOptions.RemoveEmptyEntries)) await Exec(admin, batch);
        const string password = "Test-Only-Passw0rd!";
        await Exec(admin, $@"
IF SUSER_ID('uw_least') IS NULL CREATE LOGIN uw_least WITH PASSWORD = '{password}';
IF DATABASE_PRINCIPAL_ID('uw_least') IS NULL CREATE USER uw_least FOR LOGIN uw_least;
ALTER ROLE underwriting_app ADD MEMBER uw_least;");
        var connectionString = new SqlConnectionStringBuilder(Sql.Conn) { UserID = "uw_least", Password = password }.ConnectionString;

        var app = new SqlStore(connectionString);
        Assert.NotEmpty(await app.RuleSets());
        Assert.Null(await app.FindSubmission("p1", "hash-1"));
        var referred = (await app.Save(Application("p1", Thin))).Application.Id;
        var declined = (await app.Save(Application("p2", Declined))).Application.Id;
        Assert.NotNull(await app.Application(referred));
        Assert.Equal(2, (await app.Applications(10)).Count);
        var claimed = (await app.ClaimNext("alex", Now, Lease))!;
        Assert.NotNull(await app.Case(claimed.Id));
        var done = ReviewWorkflow.Act(claimed, new ReviewAction(ReviewActionKind.Approve, "alex", "Verified by phone call", [], "a1"), Now);
        Assert.True(await app.SaveCase(done, claimed.Version, new NewAudit(Now, "alex", AuditActions.Approved, "ok")));
        await app.OpenOverride(declined, "alex", "Strong compensating factors", Now);
        Assert.Equal(2, (await app.Queue(10)).Count);
        Assert.NotEmpty(await app.Audit(null, 10));

        await using var c = await Open(connectionString);
        foreach (var forbidden in new[]
        {
            "SELECT * FROM uw.Application", "SELECT * FROM uw.Audit", "SELECT * FROM uw.vReviewCase", "UPDATE uw.ReviewCase SET Version = 9",
            "EXEC uw.usp_DemoReset", "EXEC uw.usp_SeedRuleSet N'{}'",
        })
            Assert.Equal(229, (await Refused(c, forbidden)).Number);
        await owner.Reset();
    }

    static string ProjectRoot()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !File.Exists(Path.Combine(dir.FullName, "deploy", "sql", "least-privilege.sql"))) dir = dir.Parent;
        return dir!.FullName;
    }
}
