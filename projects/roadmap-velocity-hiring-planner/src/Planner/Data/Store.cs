using System.Text.Json;
using MySqlConnector;
using Planner.Domain;

namespace Planner.Data;

public record SavedReport(int Id, DateTime CreatedAt, string Body, Dictionary<int, string> Statuses);

public class Store(string connectionString)
{
    async Task<MySqlConnection> Open()
    {
        var connection = new MySqlConnection(connectionString);
        await connection.OpenAsync();
        return connection;
    }

    public async Task Reset()
    {
        await using var db = await Open();
        var schema = await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "Data", "schema.sql"));
        await new MySqlCommand(schema, db).ExecuteNonQueryAsync();
    }

    public async Task<bool> Ping()
    {
        await using var db = await Open();
        return Convert.ToInt32(await new MySqlCommand("SELECT COUNT(*) FROM roadmap_item", db).ExecuteScalarAsync()) > 0;
    }

    public async Task<(Inputs, Plan)> Load()
    {
        await using var db = await Open();
        var engineers = await Query(db, "SELECT id,name,stream FROM engineer ORDER BY id",
            r => new Engineer(r.GetInt32(0), r.GetString(1), r.GetString(2)));
        var velocity = await Query(db, "SELECT stream,sprint,points,engineers FROM velocity ORDER BY stream,sprint",
            r => new VelocitySample(r.GetString(0), r.GetInt32(1), (double)r.GetDecimal(2), r.GetInt32(3)));
        var points = await Query(db, "SELECT item_id,stream,points FROM item_points",
            r => (Item: r.GetInt32(0), Stream: r.GetString(1), Points: r.GetInt32(2)));
        var rows = await Query(db, "SELECT id,name,customer,target_sprint,promised,deferred FROM roadmap_item ORDER BY priority",
            r => (Item: new RoadmapItem(r.GetInt32(0), r.GetString(1), r.GetString(2), r.GetInt32(3), r.GetBoolean(4),
                points.Where(p => p.Item == r.GetInt32(0)).ToDictionary(p => p.Stream, p => p.Points)), Deferred: r.GetBoolean(5)));
        var hires = await Query(db, "SELECT id,stream,start_sprint FROM plan_hire ORDER BY id",
            r => new Hire(r.GetInt32(0), r.GetString(1), r.GetInt32(2)));
        var moves = await Query(db, "SELECT engineer_id,to_stream FROM plan_move",
            r => new Transfer(r.GetInt32(0), r.GetString(1)));

        var inputs = new Inputs(engineers, velocity, rows.Select(r => r.Item).OrderBy(i => i.Id).ToList());
        var plan = new Plan(rows.Select(r => r.Item.Id).ToList(), rows.Where(r => r.Deferred).Select(r => r.Item.Id).ToList(), hires, moves);
        return (inputs, plan);
    }

    public async Task Save(Plan plan)
    {
        await using var db = await Open();
        await using var tx = await db.BeginTransactionAsync();
        async Task Run(string sql, params object[] args)
        {
            await using var command = new MySqlCommand(sql, db, tx);
            for (var i = 0; i < args.Length; i++) command.Parameters.AddWithValue($"@p{i}", args[i]);
            await command.ExecuteNonQueryAsync();
        }
        for (var i = 0; i < plan.Order.Count; i++)
            await Run("UPDATE roadmap_item SET priority=@p0, deferred=@p1 WHERE id=@p2", i + 1, plan.Deferred.Contains(plan.Order[i]), plan.Order[i]);
        await Run("DELETE FROM plan_hire");
        foreach (var h in plan.Hires) await Run("INSERT INTO plan_hire VALUES (@p0,@p1,@p2)", h.Id, h.Stream, h.StartSprint);
        await Run("DELETE FROM plan_move");
        foreach (var t in plan.Transfers) await Run("INSERT INTO plan_move VALUES (@p0,@p1)", t.EngineerId, t.ToStream);
        await tx.CommitAsync();
    }

    public async Task<SavedReport?> LastReport()
    {
        await using var db = await Open();
        var rows = await Query(db, "SELECT id,created_at,body,statuses FROM report ORDER BY id DESC LIMIT 1",
            r => new SavedReport(r.GetInt32(0), r.GetDateTime(1), r.GetString(2), JsonSerializer.Deserialize<Dictionary<int, string>>(r.GetString(3))!));
        return rows.FirstOrDefault();
    }

    public async Task AddReport(string body, Dictionary<int, string> statuses)
    {
        await using var db = await Open();
        await using var command = new MySqlCommand("INSERT INTO report (body,statuses) VALUES (@body,@statuses)", db);
        command.Parameters.AddWithValue("@body", body);
        command.Parameters.AddWithValue("@statuses", JsonSerializer.Serialize(statuses));
        await command.ExecuteNonQueryAsync();
    }

    static async Task<List<T>> Query<T>(MySqlConnection db, string sql, Func<MySqlDataReader, T> map)
    {
        var rows = new List<T>();
        await using var command = new MySqlCommand(sql, db);
        await using var reader = await command.ExecuteReaderAsync();
        while (await reader.ReadAsync()) rows.Add(map(reader));
        return rows;
    }
}
