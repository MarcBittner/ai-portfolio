using System.Data;
using Microsoft.Data.SqlClient;

namespace UpfitInventory.Api;

public sealed class SqlStore(string connectionString) : IStore
{
    private const string Columns =
        "Stock, Model, Dealer, City, GvwrLb, CurbLb, CabToAxleIn, Price, Stage, BodyCode, LastSequence, ReservedBy, Version";

    public string Kind => "sqlserver";

    public async Task Initialize()
    {
        var target = new SqlConnectionStringBuilder(connectionString);
        var database = target.InitialCatalog;
        target.InitialCatalog = "master";
        await using (var master = new SqlConnection(target.ConnectionString))
        {
            await master.OpenAsync();
            await using var create = new SqlCommand(
                "IF DB_ID(@db) IS NULL BEGIN DECLARE @sql nvarchar(300) = N'CREATE DATABASE ' + QUOTENAME(@db); EXEC (@sql); END", master);
            create.Parameters.AddWithValue("@db", database);
            await create.ExecuteNonQueryAsync();
        }
        using var schema = new StreamReader(typeof(SqlStore).Assembly.GetManifestResourceStream("schema.sql")!);
        await using var db = await Open();
        await using var apply = new SqlCommand(await schema.ReadToEndAsync(), db);
        await apply.ExecuteNonQueryAsync();
        await using var count = new SqlCommand("SELECT COUNT(*) FROM dbo.Chassis", db);
        if ((int)(await count.ExecuteScalarAsync())! == 0) await Reset();
    }

    private async Task<SqlConnection> Open()
    {
        var db = new SqlConnection(connectionString);
        await db.OpenAsync();
        return db;
    }

    private static SqlCommand Command(SqlConnection db, SqlTransaction? tx, string sql, params (string, object?)[] args)
    {
        var command = new SqlCommand(sql, db, tx);
        foreach (var (name, value) in args) command.Parameters.AddWithValue(name, value ?? DBNull.Value);
        return command;
    }

    private static Truck Read(SqlDataReader r) => new(
        new Chassis(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetInt32(4), r.GetInt32(5), r.GetInt32(6), r.GetInt32(7)),
        r.GetString(8), r.IsDBNull(9) ? null : r.GetString(9), r.GetInt32(10), r.IsDBNull(11) ? null : r.GetString(11), r.GetInt32(12));

    private static async Task<Truck?> Find(SqlConnection db, SqlTransaction? tx, string stock, string hint = "")
    {
        await using var command = Command(db, tx, $"SELECT {Columns} FROM dbo.Chassis {hint} WHERE Stock = @stock", ("@stock", stock));
        await using var reader = await command.ExecuteReaderAsync();
        return await reader.ReadAsync() ? Read(reader) : null;
    }

    public async Task<IReadOnlyList<Truck>> Trucks()
    {
        await using var db = await Open();
        await using var command = Command(db, null, $"SELECT {Columns} FROM dbo.Chassis ORDER BY Stock");
        await using var reader = await command.ExecuteReaderAsync();
        var list = new List<Truck>();
        while (await reader.ReadAsync()) list.Add(Read(reader));
        return list;
    }

    public async Task<ReserveResult> Reserve(string stock, string buyer, int expectedVersion)
    {
        await using var db = await Open();
        // One statement decides the race: the second writer no longer matches the WHERE clause.
        await using var update = Command(db, null,
            "UPDATE dbo.Chassis SET ReservedBy = @buyer, Version = Version + 1 " +
            "WHERE Stock = @stock AND Version = @version AND ReservedBy IS NULL",
            ("@buyer", buyer), ("@stock", stock), ("@version", expectedVersion));
        var won = await update.ExecuteNonQueryAsync() == 1;
        var truck = await Find(db, null, stock);
        if (won) return new ReserveResult(true, $"{stock} is reserved for {buyer}", truck);
        return new ReserveResult(false, truck is null ? "No such chassis" : FeedPolicy.Taken, truck);
    }

    public async Task<FeedEntry> Apply(UpfitEvent e)
    {
        await using var db = await Open();
        await using var tx = (SqlTransaction)await db.BeginTransactionAsync(IsolationLevel.ReadCommitted);
        // Row lock on the chassis serialises events for one truck, so two deliveries cannot both pass the checks.
        var truck = await Find(db, tx, e.Stock, "WITH (UPDLOCK, HOLDLOCK)");
        await using var seen = Command(db, tx,
            "SELECT COUNT(*) FROM dbo.FeedEvent WITH (UPDLOCK, HOLDLOCK) WHERE EventId = @id AND Outcome <> 'Duplicate'",
            ("@id", e.EventId));
        FeedEntry entry;
        if ((int)(await seen.ExecuteScalarAsync())! > 0)
        {
            entry = FeedPolicy.Duplicate(e);
        }
        else
        {
            var (outcome, detail) = FeedPolicy.Decide(truck, e);
            entry = FeedPolicy.Entry(e, outcome, detail);
            if (outcome == "Applied")
            {
                await using var update = Command(db, tx,
                    "UPDATE dbo.Chassis SET Stage = @stage, BodyCode = @body, LastSequence = @seq, Version = Version + 1 WHERE Stock = @stock",
                    ("@stage", e.Stage), ("@body", e.BodyCode), ("@seq", e.Sequence), ("@stock", e.Stock));
                await update.ExecuteNonQueryAsync();
            }
        }
        await using var insert = Command(db, tx,
            "INSERT dbo.FeedEvent (EventId, Stock, Sequence, Stage, BodyCode, Outcome, Detail) VALUES (@id, @stock, @seq, @stage, @body, @outcome, @detail)",
            ("@id", entry.EventId), ("@stock", entry.Stock), ("@seq", entry.Sequence), ("@stage", entry.Stage),
            ("@body", entry.BodyCode), ("@outcome", entry.Outcome), ("@detail", entry.Detail));
        await insert.ExecuteNonQueryAsync();
        await tx.CommitAsync();
        return entry;
    }

    public async Task<IReadOnlyList<FeedEntry>> Feed()
    {
        await using var db = await Open();
        await using var command = Command(db, null,
            "SELECT TOP (200) EventId, Stock, Sequence, Stage, BodyCode, Outcome, Detail FROM dbo.FeedEvent ORDER BY Id DESC");
        await using var r = await command.ExecuteReaderAsync();
        var list = new List<FeedEntry>();
        while (await r.ReadAsync())
            list.Add(new FeedEntry(r.GetString(0), r.GetString(1), r.GetInt32(2), r.GetString(3), r.GetString(4), r.GetString(5), r.GetString(6)));
        return list;
    }

    public async Task Reset()
    {
        await using var db = await Open();
        await using var tx = (SqlTransaction)await db.BeginTransactionAsync();
        await using (var clear = Command(db, tx, "DELETE dbo.FeedEvent; DELETE dbo.Chassis;"))
            await clear.ExecuteNonQueryAsync();
        foreach (var t in Catalog.Seed())
        {
            var c = t.Chassis;
            await using var insert = Command(db, tx,
                $"INSERT dbo.Chassis ({Columns}) VALUES (@a, @b, @c, @d, @e, @f, @g, @h, @i, @j, @k, @l, @m)",
                ("@a", c.Stock), ("@b", c.Model), ("@c", c.Dealer), ("@d", c.City), ("@e", c.GvwrLb), ("@f", c.CurbLb),
                ("@g", c.CabToAxleIn), ("@h", c.Price), ("@i", t.Stage), ("@j", t.BodyCode), ("@k", t.LastSequence),
                ("@l", t.ReservedBy), ("@m", t.Version));
            await insert.ExecuteNonQueryAsync();
        }
        await tx.CommitAsync();
    }
}
