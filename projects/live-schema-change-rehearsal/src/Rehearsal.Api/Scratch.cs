using System.Data;
using System.Security.Cryptography;
using System.Text;
using Npgsql;

namespace Rehearsal.Api;

/// <summary>Makes one throwaway database per request and a login that owns nothing outside it.</summary>
public class ScratchServer
{
    public const string Role = "rehearsal_guest";

    readonly NpgsqlConnectionStringBuilder admin;
    readonly string guestPassword;
    readonly SemaphoreSlim seat = new(1);
    readonly SemaphoreSlim setup = new(1);
    readonly TimeSpan patience;
    bool ready;

    public ScratchServer(string databaseUrl, TimeSpan? patience = null)
    {
        admin = Parse(databaseUrl);
        // Derived, not random: two copies of the app on one server must agree on it.
        guestPassword = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(Role + admin.Password)));
        this.patience = patience ?? TimeSpan.FromSeconds(20);
    }

    public static NpgsqlConnectionStringBuilder Parse(string url)
    {
        var b = url.StartsWith("postgres://") || url.StartsWith("postgresql://") ? FromUri(new Uri(url)) : new(url);
        b.Pooling = false;
        b.IncludeErrorDetail = true;
        b.Timeout = 5;
        return b;
    }

    static NpgsqlConnectionStringBuilder FromUri(Uri u)
    {
        var user = u.UserInfo.Split(':', 2);
        return new()
        {
            Host = u.Host, Port = u.Port > 0 ? u.Port : 5432, Database = u.AbsolutePath.Trim('/'),
            Username = Uri.UnescapeDataString(user[0]),
            Password = user.Length > 1 ? Uri.UnescapeDataString(user[1]) : null,
        };
    }

    public async Task Ping(CancellationToken ct)
    {
        await using var c = await Connect(admin, ct);
        await c.Run("SELECT 1", ct);
    }

    /// <summary>One rehearsal at a time keeps the memory of a small machine predictable; others wait their turn.</summary>
    public async Task<ScratchDatabase> Open(CancellationToken ct)
    {
        if (!await seat.WaitAsync(patience, ct)) throw new BusyException();
        try
        {
            await Prepare(ct);
            var name = "rehearsal_" + Guid.NewGuid().ToString("N");
            await using (var c = await Connect(admin, ct))
            {
                await c.Run($"CREATE DATABASE {name}", ct);
                await c.Run($"REVOKE ALL ON DATABASE {name} FROM PUBLIC", ct);
                await c.Run($"GRANT CONNECT ON DATABASE {name} TO {Role}", ct);
            }
            var owner = new NpgsqlConnectionStringBuilder(admin.ConnectionString) { Database = name };
            var guest = new NpgsqlConnectionStringBuilder(owner.ConnectionString) { Username = Role, Password = guestPassword };
            var db = new ScratchDatabase(owner, guest, async () =>
            {
                try { await Drop(name); }
                finally { seat.Release(); }
            });
            try
            {
                await using var c = await Connect(owner, ct);
                await c.Run($"GRANT CREATE, USAGE ON SCHEMA public TO {Role}", ct);
                await c.Run("REVOKE EXECUTE ON FUNCTION pg_terminate_backend(int, bigint), pg_cancel_backend(int), pg_stat_get_activity(int) FROM PUBLIC", ct);
                await c.Run("REVOKE SELECT ON pg_stat_activity FROM PUBLIC", ct);
            }
            catch
            {
                await Drop(name);
                throw;
            }
            return db;
        }
        catch
        {
            seat.Release();
            throw;
        }

        async Task Drop(string name)
        {
            await using var c = await Connect(admin, CancellationToken.None);
            await c.Run($"DROP DATABASE IF EXISTS {name} WITH (FORCE)", CancellationToken.None);
        }
    }

    async Task Prepare(CancellationToken ct)
    {
        if (ready) return;
        await setup.WaitAsync(ct);
        try
        {
            await using var c = await Connect(admin, ct);
            var verb = await c.Scalar<bool>($"SELECT EXISTS (SELECT FROM pg_roles WHERE rolname = '{Role}')", ct) ? "ALTER" : "CREATE";
            await c.Run($"{verb} ROLE {Role} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD '{guestPassword}'", ct);
            await c.Run($"REVOKE CONNECT ON DATABASE {Sql.Quote(admin.Database!)}, template1 FROM PUBLIC", ct);
            ready = true;
        }
        finally { setup.Release(); }
    }

    internal static async Task<NpgsqlConnection> Connect(NpgsqlConnectionStringBuilder b, CancellationToken ct)
    {
        for (var attempt = 1; ; attempt++)
        {
            var c = new NpgsqlConnection(b.ConnectionString);
            try
            {
                await c.OpenAsync(ct);
                return c;
            }
            // PostgreSQL restarts itself after a statement crashed it. The next visitor waits instead of failing.
            catch (PostgresException e) when (e.SqlState == PostgresErrorCodes.CannotConnectNow && attempt < 40)
            {
                await c.DisposeAsync();
                await Task.Delay(250, ct);
            }
            catch
            {
                await c.DisposeAsync();
                throw;
            }
        }
    }
}

public sealed class ScratchDatabase(NpgsqlConnectionStringBuilder owner, NpgsqlConnectionStringBuilder guest, Func<Task> drop) : IAsyncDisposable
{
    readonly List<NpgsqlConnection> open = [];

    public Task<NpgsqlConnection> Guest(CancellationToken ct) => Keep(guest, ct);

    public Task<NpgsqlConnection> Watcher(CancellationToken ct) => Keep(owner, ct);

    async Task<NpgsqlConnection> Keep(NpgsqlConnectionStringBuilder b, CancellationToken ct)
    {
        var c = await ScratchServer.Connect(b, ct);
        open.Add(c);
        return c;
    }

    public async ValueTask DisposeAsync()
    {
        await drop();
        foreach (var c in open)
        {
            try { await c.DisposeAsync(); }
            catch (Exception e) when (e is NpgsqlException or InvalidOperationException) { }
        }
    }
}

public static class Sql
{
    public static async Task<int> Run(this NpgsqlConnection c, string sql, CancellationToken ct)
    {
        await using var cmd = Command(c, sql);
        return await cmd.ExecuteNonQueryAsync(ct);
    }

    public static async Task<T> Scalar<T>(this NpgsqlConnection c, string sql, CancellationToken ct)
    {
        await using var cmd = Command(c, sql);
        return (T)(await cmd.ExecuteScalarAsync(ct))!;
    }

    public static async Task<List<T>> List<T>(this NpgsqlConnection c, string sql, Func<NpgsqlDataReader, T> map, CancellationToken ct)
    {
        await using var cmd = Command(c, sql);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var rows = new List<T>();
        while (await reader.ReadAsync(ct)) rows.Add(map(reader));
        return rows;
    }

    static NpgsqlCommand Command(NpgsqlConnection c, string sql) => c.State == ConnectionState.Open
        ? new(sql, c) { CommandTimeout = 0 }
        : throw new NpgsqlException("The connection was lost.");

    public static string Quote(string identifier) => "\"" + identifier.Replace("\"", "\"\"") + "\"";

    public static string Text(string value) => "'" + value.Replace("'", "''") + "'";
}
