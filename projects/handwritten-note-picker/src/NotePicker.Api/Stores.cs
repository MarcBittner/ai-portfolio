using System.Data;
using Microsoft.Data.SqlClient;

namespace NotePicker.Api;

public interface IStore
{
    string Kind { get; }
    Task<Account?> Find(int id, CancellationToken ct = default);
    Task<IReadOnlyList<Ranked>> Rank(CancellationToken ct = default);
    Task<IReadOnlyList<Blocked>> BlockedAccounts(CancellationToken ct = default);
    Task<IReadOnlyList<PlayHistory>> History(CancellationToken ct = default);
}

public sealed class MemoryStore : IStore
{
    public string Kind => "memory";

    public Task<Account?> Find(int id, CancellationToken ct = default) => Task.FromResult(Seed.Accounts.FirstOrDefault(a => a.Id == id));

    public Task<IReadOnlyList<Ranked>> Rank(CancellationToken ct = default)
    {
        var lift = Seed.History.ToDictionary(h => h.Play, h => Math.Max(Lift.Of(h), Lift.Floor));
        IReadOnlyList<Ranked> ranked = Seed.Accounts
            .Where(a => Eligibility.BlockReason(a) is null)
            .Select(a => new Ranked(a, lift[a.Play], Math.Round(a.AnnualValue * (decimal)lift[a.Play], 0, MidpointRounding.AwayFromZero)))
            .OrderByDescending(r => r.ExpectedAdded).ThenBy(r => r.Account.Id)
            .ToList();
        return Task.FromResult(ranked);
    }

    public Task<IReadOnlyList<Blocked>> BlockedAccounts(CancellationToken ct = default)
    {
        IReadOnlyList<Blocked> blocked = Seed.Accounts
            .Select(a => (a, reason: Eligibility.BlockReason(a)))
            .Where(x => x.reason is not null)
            .Select(x => new Blocked(x.a, x.reason!))
            .ToList();
        return Task.FromResult(blocked);
    }

    public Task<IReadOnlyList<PlayHistory>> History(CancellationToken ct = default) => Task.FromResult(Seed.History);
}

public sealed class SqlStore(string connectionString) : IStore
{
    public string Kind => "sqlserver";

    private async Task<List<T>> Query<T>(string sql, CommandType type, Func<SqlDataReader, T> map, CancellationToken ct, params SqlParameter[] args)
    {
        await using var db = new SqlConnection(connectionString);
        await db.OpenAsync(ct);
        await using var cmd = new SqlCommand(sql, db) { CommandType = type };
        cmd.Parameters.AddRange(args);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var rows = new List<T>();
        while (await reader.ReadAsync(ct)) rows.Add(map(reader));
        return rows;
    }

    private const string Columns = "Id, Company, FirstName, Role, Rep, AnnualValue, Play, Fact, DaysSinceTouch, DaysSinceLetter, OptedOut, AddressVerified, OpenComplaint";

    private static Account Read(SqlDataReader r) => new(
        r.GetInt32(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4), r.GetDecimal(5), r.GetString(6), r.GetString(7),
        r.GetInt32(8), r.IsDBNull(9) ? null : r.GetInt32(9), r.GetBoolean(10), r.GetBoolean(11), r.GetBoolean(12));

    public async Task<Account?> Find(int id, CancellationToken ct = default) =>
        (await Query($"SELECT {Columns} FROM dbo.Accounts WHERE Id = @id", CommandType.Text, Read, ct, new SqlParameter("@id", id))).FirstOrDefault();

    public async Task<IReadOnlyList<Ranked>> Rank(CancellationToken ct = default) =>
        await Query("dbo.usp_RankAccounts", CommandType.StoredProcedure,
            r => new Ranked(Read(r), r.GetDouble(13), r.GetDecimal(14)), ct, new SqlParameter("@floor", Lift.Floor));

    public async Task<IReadOnlyList<Blocked>> BlockedAccounts(CancellationToken ct = default) =>
        await Query("dbo.usp_BlockedAccounts", CommandType.StoredProcedure, r => new Blocked(Read(r), r.GetString(13)), ct);

    public async Task<IReadOnlyList<PlayHistory>> History(CancellationToken ct = default) =>
        await Query("SELECT Play, Mailed, MailedMeetings, Held, HeldMeetings FROM dbo.PlayHistory ORDER BY SortOrder", CommandType.Text,
            r => new PlayHistory(r.GetString(0), r.GetInt32(1), r.GetInt32(2), r.GetInt32(3), r.GetInt32(4)), ct);
}
