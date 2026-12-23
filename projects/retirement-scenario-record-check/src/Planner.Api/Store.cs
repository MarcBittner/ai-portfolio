using Npgsql;

namespace Planner.Api;

public sealed class Store(NpgsqlDataSource db)
{
    private const string Schema = """
        create table if not exists legacy_record (id text primary key, extract text not null);
        create table if not exists payroll (employee_id text not null references legacy_record(id) on delete cascade,
            effective date not null, annual numeric(10,2) not null, primary key (employee_id, effective));
        create table if not exists correction (employee_id text not null references legacy_record(id) on delete cascade,
            finding_id text not null, primary key (employee_id, finding_id));
        """;

    public static string ConnectionString(string url)
    {
        var u = new Uri(url);
        var user = u.UserInfo.Split(':', 2);
        return new NpgsqlConnectionStringBuilder
        {
            Host = u.Host,
            Port = u.Port > 0 ? u.Port : 5432,
            Database = u.AbsolutePath.TrimStart('/'),
            Username = Uri.UnescapeDataString(user[0]),
            Password = user.Length > 1 ? Uri.UnescapeDataString(user[1]) : null,
            MaxPoolSize = 8,
        }.ConnectionString;
    }

    public async Task InitAsync()
    {
        await using (var cmd = db.CreateCommand(Schema)) await cmd.ExecuteNonQueryAsync();
        await using var count = db.CreateCommand("select count(*) from legacy_record");
        if ((long)(await count.ExecuteScalarAsync())! == 0) await ResetAsync();
    }

    public async Task ResetAsync()
    {
        await using var connection = await db.OpenConnectionAsync();
        await using var tx = await connection.BeginTransactionAsync();
        // Serialises two visitors pressing Reset at once.
        await Run("lock table legacy_record in exclusive mode");
        await Run("delete from legacy_record");
        foreach (var person in Seed.People)
        {
            await Run("insert into legacy_record values ($1, $2)", person.Id, person.Extract);
            foreach (var s in person.Payroll)
                await Run("insert into payroll values ($1, $2, $3)", person.Id, s.Effective, s.Annual);
        }
        await tx.CommitAsync();

        async Task Run(string sql, params object[] args)
        {
            await using var cmd = new NpgsqlCommand(sql, connection, tx);
            foreach (var a in args) cmd.Parameters.Add(new NpgsqlParameter { Value = a });
            await cmd.ExecuteNonQueryAsync();
        }
    }

    public async Task<List<string>> ExtractsAsync()
    {
        var list = new List<string>();
        await using var cmd = db.CreateCommand("select extract from legacy_record order by id");
        await using var r = await cmd.ExecuteReaderAsync();
        while (await r.ReadAsync()) list.Add(r.GetString(0));
        return list;
    }

    public async Task<string?> ExtractAsync(string id)
    {
        await using var cmd = Command("select extract from legacy_record where id = $1", id);
        return (string?)await cmd.ExecuteScalarAsync();
    }

    public async Task<List<Salary>> PayrollAsync(string id)
    {
        var list = new List<Salary>();
        await using var cmd = Command("select effective, annual from payroll where employee_id = $1 order by effective", id);
        await using var r = await cmd.ExecuteReaderAsync();
        while (await r.ReadAsync()) list.Add(new Salary(r.GetFieldValue<DateOnly>(0), r.GetDecimal(1)));
        return list;
    }

    public async Task<HashSet<string>> CorrectionsAsync(string id)
    {
        var set = new HashSet<string>();
        await using var cmd = Command("select finding_id from correction where employee_id = $1", id);
        await using var r = await cmd.ExecuteReaderAsync();
        while (await r.ReadAsync()) set.Add(r.GetString(0));
        return set;
    }

    public async Task SetCorrectionAsync(string id, string finding, bool on)
    {
        await using var cmd = Command(on
            ? "insert into correction values ($1, $2) on conflict do nothing"
            : "delete from correction where employee_id = $1 and finding_id = $2", id, finding);
        await cmd.ExecuteNonQueryAsync();
    }

    private NpgsqlCommand Command(string sql, params object[] args)
    {
        var cmd = db.CreateCommand(sql);
        foreach (var a in args) cmd.Parameters.Add(new NpgsqlParameter { Value = a });
        return cmd;
    }
}
