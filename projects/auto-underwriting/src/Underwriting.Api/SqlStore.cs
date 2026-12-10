using System.Data;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Data.SqlClient;

namespace Underwriting.Api;

/// <summary>SQL Server store. All access is through stored procedures in schema uw, so the app login needs EXECUTE only.</summary>
public sealed class SqlStore(string connectionString, int applicationCap = MemoryStore.DefaultCap) : IUnderwritingStore
{
    const int DemoCapError = 51001;
    const int NotFoundError = 51004;
    const int OverrideExistsError = 51006;
    const int CommandTimeoutSeconds = 15;

    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { Converters = { new JsonStringEnumConverter() } };

    const int BusyError = 51002;
    const int Attempts = 4;
    // Severity 20 and up means the connection is gone. On Linux a dropped connection has no error number to match.
    const int ConnectionLost = 20;

    // Deadlock victim, lock timeouts, and Azure SQL's documented transient errors.
    static readonly HashSet<int> TransientErrors =
    [
        233, 997, 1204, 1205, 1222, 4060, 4221, 10060, 10928, 10929,
        40143, 40197, 40501, 40540, 40613, 42108, 42109, 49918, 49919, 49920,
    ];

    public string Kind => "sqlserver";

    // Retries deadlock victims and dropped connections, each time on a new connection. Safe because every procedure is idempotent:
    // by Idempotency-Key, by version, or by a request token created once per call and resent with each retry.
    async Task<T> Query<T>(string proc, Func<SqlDataReader, Task<T>> read, CancellationToken ct, params SqlParameter[] parameters)
    {
        for (var attempt = 1; ; attempt++)
        {
            try
            {
                await using var c = new SqlConnection(connectionString);
                await c.OpenAsync(ct);
                await using var cmd = Proc(c, proc, parameters);
                try
                {
                    await using var r = await cmd.ExecuteReaderAsync(ct);
                    var result = await read(r);
                    // An error raised after the first result set only surfaces when the reader is advanced past it.
                    while (await r.NextResultAsync(ct)) { }
                    return result;
                }
                finally
                {
                    // A parameter can belong to only one command at a time.
                    cmd.Parameters.Clear();
                }
            }
            catch (SqlException e) when (attempt < Attempts && !ct.IsCancellationRequested && (e.Class >= ConnectionLost || TransientErrors.Contains(e.Number)))
            {
                await Task.Delay(TimeSpan.FromMilliseconds(100 << attempt), ct);
            }
            catch (SqlException e) when (e.Number == BusyError)
            {
                throw new StoreBusyException();
            }
        }
    }

    static SqlCommand Proc(SqlConnection c, string name, params SqlParameter[] parameters)
    {
        var cmd = new SqlCommand(name, c) { CommandType = CommandType.StoredProcedure, CommandTimeout = CommandTimeoutSeconds };
        cmd.Parameters.AddRange(parameters);
        return cmd;
    }

    static SqlParameter Param(string name, SqlDbType type, object? value) => new(name, type) { Value = value ?? DBNull.Value };
    static SqlParameter BigInt(string name, long? value) => Param(name, SqlDbType.BigInt, value);
    static SqlParameter Int(string name, int value) => Param(name, SqlDbType.Int, value);
    static SqlParameter Bit(string name, bool value) => Param(name, SqlDbType.Bit, value);
    static SqlParameter Token() => Param("@RequestToken", SqlDbType.UniqueIdentifier, Guid.NewGuid());

    static SqlParameter Time(string name, DateTimeOffset? value)
    {
        var p = Param(name, SqlDbType.DateTimeOffset, value);
        p.Scale = 7;
        return p;
    }

    static SqlParameter NVarChar(string name, int size, string? value) => Text(name, SqlDbType.NVarChar, size, value);
    static SqlParameter VarChar(string name, int size, string? value) => Text(name, SqlDbType.VarChar, size, value);
    static SqlParameter JsonText<T>(string name, T value) => NVarChar(name, -1, JsonSerializer.Serialize(value, Json));

    // SqlClient silently truncates a value longer than the parameter, which would make two long keys equal.
    static SqlParameter Text(string name, SqlDbType type, int size, string? value) =>
        value is not null && size > 0 && value.Length > size
            ? throw new ArgumentException($"{name} is longer than {size} characters")
            : new SqlParameter(name, type, size) { Value = (object?)value ?? DBNull.Value };

    static T FromJson<T>(string json) => JsonSerializer.Deserialize<T>(json, Json)!;
    static T Parse<T>(string value) where T : struct, Enum => Enum.Parse<T>(value);
    static string? NullableString(SqlDataReader r, int i) => r.IsDBNull(i) ? null : r.GetString(i);
    static DateTimeOffset? NullableTime(SqlDataReader r, int i) => r.IsDBNull(i) ? null : r.GetDateTimeOffset(i);
    static decimal? NullableDecimal(SqlDataReader r, int i) => r.IsDBNull(i) ? null : r.GetDecimal(i);

    internal static async Task SeedRuleSet(SqlConnection c, RuleSet ruleSet, CancellationToken ct)
    {
        await using var cmd = Proc(c, "uw.usp_SeedRuleSet", JsonText("@Json", ruleSet));
        await cmd.ExecuteNonQueryAsync(ct);
    }

    public Task<IReadOnlyList<RuleSet>> RuleSets(CancellationToken ct = default) =>
        Query<IReadOnlyList<RuleSet>>("uw.usp_RuleSets", async r =>
        {
            var heads = new List<(int Version, DateTimeOffset From)>();
            while (await r.ReadAsync(ct)) heads.Add((r.GetInt32(0), r.GetDateTimeOffset(1)));

            await r.NextResultAsync(ct);
            var rules = new List<(int Version, RuleDefinition Rule)>();
            while (await r.ReadAsync(ct))
                rules.Add((r.GetInt32(0), new RuleDefinition(r.GetString(1), r.GetString(2), Parse<Metric>(r.GetString(3)), Parse<Direction>(r.GetString(4)),
                    NullableDecimal(r, 5), NullableDecimal(r, 6), NullableDecimal(r, 7), NullableString(r, 8), r.GetString(9), r.GetInt32(10))));

            await r.NextResultAsync(ct);
            var tiers = new List<(int Version, RiskTier Tier)>();
            while (await r.ReadAsync(ct))
                tiers.Add((r.GetInt32(0), new RiskTier(r.GetString(1), r.GetInt32(2), r.GetInt32(3), r.GetInt32(4))));

            var rulesBy = rules.ToLookup(x => x.Version, x => x.Rule);
            var tiersBy = tiers.ToLookup(x => x.Version, x => x.Tier);
            return heads.Select(h => new RuleSet(h.Version, h.From, rulesBy[h.Version].ToList(), tiersBy[h.Version].ToList())).ToList();
        }, ct);

    static ApplicationRecord ReadApplication(SqlDataReader r) => new(
        r.GetInt64(0), r.GetString(1), r.GetString(2),
        new LoanRequest(r.GetInt64(3), r.GetInt32(4), r.GetInt64(5), r.GetInt64(6)),
        r.GetDateTimeOffset(7),
        new DecisionRecord(FromJson<RuleInputs>(r.GetString(10)), FromJson<List<PullResult>>(r.GetString(11)), r.GetInt32(8),
            FromJson<DecisionResult>(r.GetString(12)), r.GetDateTimeOffset(9)));

    static SaveResult SameSubmission(SqlDataReader r, string requestHash, bool duplicate) =>
        string.Equals(r.GetString(13), requestHash, StringComparison.Ordinal)
            ? new SaveResult(ReadApplication(r), duplicate)
            : throw new IdempotencyConflictException();

    public Task<SaveResult?> FindSubmission(string idempotencyKey, string requestHash, CancellationToken ct = default) =>
        Query("uw.usp_FindSubmission", async r => await r.ReadAsync(ct) ? SameSubmission(r, requestHash, true) : null,
            ct, NVarChar("@IdempotencyKey", 100, idempotencyKey));

    public async Task<SaveResult> Save(NewApplication a, CancellationToken ct = default)
    {
        var d = a.Decision;
        try
        {
            return await Query("uw.usp_Save", async r =>
            {
                await r.ReadAsync(ct);
                var duplicate = r.GetBoolean(0);
                await r.NextResultAsync(ct);
                await r.ReadAsync(ct);
                return SameSubmission(r, a.RequestHash, duplicate);
            }, ct,
                NVarChar("@IdempotencyKey", 100, a.IdempotencyKey),
                NVarChar("@RequestHash", 128, a.RequestHash),
                NVarChar("@ApplicantName", 200, a.Applicant.Name),
                VarChar("@SsnLast4", 4, a.Applicant.SsnLast4),
                VarChar("@SsnHash", 64, a.Applicant.SsnHash),
                BigInt("@LoanAmountCents", a.Loan.LoanAmountCents),
                Int("@TermMonths", a.Loan.TermMonths),
                BigInt("@CollateralValueCents", a.Loan.CollateralValueCents),
                BigInt("@StatedMonthlyIncomeCents", a.Loan.StatedMonthlyIncomeCents),
                Time("@SubmittedAt", a.SubmittedAt),
                Int("@RuleSetVersion", d.RuleSetVersion),
                VarChar("@SystemOutcome", 24, d.Result.Outcome.ToString()),
                Time("@DecidedAt", d.DecidedAt),
                JsonText("@InputsJson", d.Inputs),
                JsonText("@PullsJson", d.Pulls),
                JsonText("@ResultJson", d.Result),
                NVarChar("@DecidedDetail", 1000, $"{d.Result.Outcome} under rule set v{d.RuleSetVersion}"),
                VarChar("@CaseKind", 20, a.Case?.Kind.ToString()),
                Bit("@RequiresSecondReviewer", a.Case?.RequiresSecondReviewer ?? false),
                JsonText("@ReasonsJson", a.Case?.Reasons ?? []),
                Time("@SlaDueAt", a.Case?.SlaDueAt),
                NVarChar("@RoutedDetail", 1000, a.Case is { } n ? $"Sent to review: {n.Kind}" : null),
                Int("@Cap", applicationCap));
        }
        catch (SqlException e) when (e.Number == DemoCapError)
        {
            throw new DemoCapException();
        }
    }

    public Task<ApplicationRecord?> Application(long id, CancellationToken ct = default) =>
        Query("uw.usp_GetApplication", async r => await r.ReadAsync(ct) ? ReadApplication(r) : null, ct, BigInt("@Id", id));

    public Task<IReadOnlyList<ApplicationSummary>> Applications(int take, CancellationToken ct = default) =>
        Query<IReadOnlyList<ApplicationSummary>>("uw.usp_Applications", async r =>
        {
            var list = new List<ApplicationSummary>();
            while (await r.ReadAsync(ct))
            {
                var system = Parse<Outcome>(r.GetString(3));
                Outcome? final = NullableString(r, 4) switch
                {
                    null => system,
                    nameof(ReviewStatus.Approved) => Outcome.Approve,
                    nameof(ReviewStatus.Declined) => Outcome.Decline,
                    _ => null,
                };
                list.Add(new ApplicationSummary(r.GetInt64(0), r.GetString(1), r.GetInt64(2), system, final, r.GetDateTimeOffset(5)));
            }
            return list;
        }, ct, Int("@Take", Math.Max(take, 0)));

    static ReviewCase ReadCase(SqlDataReader r) => new(
        r.GetInt64(0), r.GetInt64(1), Parse<ExceptionKind>(r.GetString(2)), Parse<ReviewStatus>(r.GetString(3)), r.GetBoolean(4),
        FromJson<List<string>>(r.GetString(5)), r.GetDateTimeOffset(6), r.GetDateTimeOffset(7), NullableString(r, 8), NullableTime(r, 9),
        NullableString(r, 10), NullableString(r, 11), NullableTime(r, 12), FromJson<List<string>>(r.GetString(13)), NullableString(r, 14), r.GetInt32(15));

    static QueueItem ReadItem(SqlDataReader r) => new(ReadCase(r), r.GetString(16), r.GetInt64(17));

    public Task<IReadOnlyList<QueueItem>> Queue(int take, CancellationToken ct = default) =>
        Query<IReadOnlyList<QueueItem>>("uw.usp_Queue", async r =>
        {
            var list = new List<QueueItem>();
            while (await r.ReadAsync(ct)) list.Add(ReadItem(r));
            return list;
        }, ct, Int("@Take", Math.Max(take, 0)));

    public Task<QueueItem?> Case(long id, CancellationToken ct = default) =>
        Query("uw.usp_GetCase", async r => await r.ReadAsync(ct) ? ReadItem(r) : null, ct, BigInt("@Id", id));

    public Task<ReviewCase?> ClaimNext(string reviewer, DateTimeOffset now, TimeSpan lease, CancellationToken ct = default) =>
        Query("uw.usp_ClaimNext", async r => await r.ReadAsync(ct) ? ReadCase(r) : null, ct,
            NVarChar("@Reviewer", 50, reviewer), Time("@Now", now), Time("@LeaseExpiresAt", now + lease), Token());

    public Task<bool> SaveCase(ReviewCase updated, int expectedVersion, NewAudit audit, CancellationToken ct = default) =>
        Query("uw.usp_SaveCase", async r => await r.ReadAsync(ct) && r.GetBoolean(0), ct,
            BigInt("@Id", updated.Id),
            Int("@ExpectedVersion", expectedVersion),
            Int("@Version", updated.Version),
            VarChar("@Status", 24, updated.Status.ToString()),
            NVarChar("@ClaimedBy", 50, updated.ClaimedBy),
            Time("@LeaseExpiresAt", updated.LeaseExpiresAt),
            NVarChar("@FirstReviewer", 50, updated.FirstReviewer),
            NVarChar("@ResolvedBy", 50, updated.ResolvedBy),
            Time("@ResolvedAt", updated.ResolvedAt),
            JsonText("@ReasonCodesJson", updated.ReasonCodes),
            NVarChar("@LastActionKey", 200, updated.LastActionKey),
            Time("@At", audit.At),
            NVarChar("@Actor", 50, audit.Actor),
            VarChar("@Action", 32, audit.Action),
            NVarChar("@Detail", 1000, audit.Detail),
            Token());

    public async Task<ReviewCase> OpenOverride(long applicationId, string reviewer, string reason, DateTimeOffset now, CancellationToken ct = default)
    {
        reason = ReviewWorkflow.RequireReason(reason);
        try
        {
            return await Query("uw.usp_OpenOverride", async r =>
            {
                await r.ReadAsync(ct);
                return ReadCase(r);
            }, ct,
                BigInt("@ApplicationId", applicationId),
                NVarChar("@Reviewer", 50, reviewer),
                NVarChar("@Reason", 1000, reason),
                JsonText("@ReasonsJson", new[] { reason }),
                Time("@Now", now),
                Time("@SlaDueAt", now + ReviewWorkflow.Sla(ExceptionKind.DeclineOverride)),
                Token());
        }
        catch (SqlException e) when (e.Number is >= NotFoundError and <= OverrideExistsError)
        {
            var parts = e.Message.Split('|', 2);
            throw new ReviewRuleException(parts[0], parts[1]);
        }
    }

    public Task<IReadOnlyList<AuditEntry>> Audit(long? applicationId, int take, CancellationToken ct = default) =>
        Query<IReadOnlyList<AuditEntry>>("uw.usp_Audit", async r =>
        {
            var list = new List<AuditEntry>();
            while (await r.ReadAsync(ct))
                list.Add(new AuditEntry(r.GetInt64(0), r.GetDateTimeOffset(1), r.GetInt64(2), r.IsDBNull(3) ? null : r.GetInt64(3),
                    r.GetString(4), r.GetString(5), r.GetString(6)));
            return list;
        }, ct, BigInt("@ApplicationId", applicationId), Int("@Take", Math.Max(take, 0)));

    public Task Reset(CancellationToken ct = default) => Query("uw.usp_DemoReset", _ => Task.FromResult(true), ct);
}
