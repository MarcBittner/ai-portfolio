using System.Text.Json;
using Npgsql;

namespace SyncRunner;

public class Refused(string message) : Exception(message);

public record IssueRow(int Id, string Key, string Pipeline, string ExternalId, string Code, string Tier,
    decimal Amount, int Version, int RunId, string Status, string Reason);

public class Store(NpgsqlDataSource db)
{
    public static string ConnectionString(string url)
    {
        if (!url.StartsWith("postgres")) return url;
        var uri = new Uri(url);
        var user = uri.UserInfo.Split(':', 2);
        return new NpgsqlConnectionStringBuilder
        {
            Host = uri.Host,
            Port = uri.Port < 0 ? 5432 : uri.Port,
            Username = Uri.UnescapeDataString(user[0]),
            Password = user.Length > 1 ? Uri.UnescapeDataString(user[1]) : null,
            Database = uri.AbsolutePath.TrimStart('/'),
        }.ConnectionString;
    }

    public async Task Reset() =>
        await Execute(await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "Data", "schema.sql")));

    public async Task<int> StartRun(string pipeline) =>
        (int)(await Scalar("insert into run (pipeline, status) values ($1, 'running') returning id", pipeline))!;

    public Task FinishRun(int run, string status, List<Step> steps, IEnumerable<Outcome> outcomes)
    {
        var all = outcomes.ToList();
        return Execute(
            "update run set status = $2, steps = $3::jsonb, applied = $4, unchanged = $5, held = $6, rejected = $7 where id = $1",
            run, status, JsonSerializer.Serialize(steps, new JsonSerializerOptions(JsonSerializerDefaults.Web)),
            all.Count(o => o == Outcome.Applied), all.Count(o => o == Outcome.Unchanged),
            all.Count(o => o == Outcome.Held), all.Count(o => o == Outcome.Rejected));
    }

    public async Task<Decision> Preview(Pipeline p, Row row)
    {
        if (await Scalar("select 1 from applied where key = $1", Rules.Key(p.Id, row)) is not null)
            return new(Outcome.Unchanged, "Already written under this key.");
        return Rules.Decide(p.Kind, row, await Known(p.Kind, row.Code), await CurrentValue(p.Kind, row), p.ApprovalBelowPercent, false);
    }

    /// <summary>The value and its idempotency key are written in one transaction, so a retry cannot apply a record twice.</summary>
    public async Task<Decision> Apply(Pipeline p, Row row, int run, bool approved)
    {
        var key = Rules.Key(p.Id, row);
        if (await Scalar("select 1 from applied where key = $1", key) is not null)
            return new(Outcome.Unchanged, "Already written under this key.");

        var decision = Rules.Decide(p.Kind, row, await Known(p.Kind, row.Code), await CurrentValue(p.Kind, row), p.ApprovalBelowPercent, approved);
        if (decision.Outcome is Outcome.Held or Outcome.Rejected)
        {
            await Execute(
                """
                insert into issue (key, pipeline, external_id, code, tier, amount, version, run_id, status, reason)
                values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) on conflict (key) do nothing
                """,
                key, p.Id, row.Id, row.Code, row.Tier, row.Amount, row.Version, run,
                decision.Outcome == Outcome.Held ? "held" : "rejected", decision.Reason);
            return decision;
        }
        if (decision.Outcome == Outcome.Unchanged) return decision;

        await using var connection = await db.OpenConnectionAsync();
        await using var tx = await connection.BeginTransactionAsync();
        await using (var insert = Command(connection, "insert into applied (key, run_id) values ($1, $2)", key, run))
            await insert.ExecuteNonQueryAsync();
        await using (var write = Command(connection,
            """
            insert into current_value (kind, code, tier, amount, version, run_id) values ($1, $2, $3, $4, $5, $6)
            on conflict (kind, code, tier) do update set amount = excluded.amount, version = excluded.version, run_id = excluded.run_id
            """, p.Kind, row.Code, row.Tier, row.Amount, row.Version, run))
            await write.ExecuteNonQueryAsync();
        await tx.CommitAsync();
        return decision;
    }

    public async Task<IssueRow> OpenIssue(int id)
    {
        var rows = await Query("select * from issue where id = $1 and status in ('held', 'rejected')", ReadIssue, id);
        return rows.Count == 1 ? rows[0] : throw new Refused("That record is already dealt with.");
    }

    public Task Close(int issue, string status, string reason) =>
        Execute("update issue set status = $2, reason = $3 where id = $1", issue, status, reason);

    public Task Audit(string actor, string detail) =>
        Execute("insert into audit (actor, detail) values ($1, $2)", actor, detail);

    public Task<List<IssueRow>> OpenIssues() =>
        Query("select * from issue where status in ('held', 'rejected') order by status, id", ReadIssue);

    public Task<List<object>> Runs() => Query<object>(
        "select id, pipeline, at, status, steps::text, applied, unchanged, held, rejected from run order by id desc limit 20",
        r => new
        {
            id = r.GetInt32(0), pipeline = r.GetString(1), at = r.GetDateTime(2), status = r.GetString(3),
            steps = JsonSerializer.Deserialize<JsonElement>(r.GetString(4)), applied = r.GetInt32(5),
            unchanged = r.GetInt32(6), held = r.GetInt32(7), rejected = r.GetInt32(8),
        });

    public Task<List<object>> AuditLog() => Query<object>(
        "select at, actor, detail from audit order by id desc limit 30",
        r => new { at = r.GetDateTime(0), actor = r.GetString(1), detail = r.GetString(2) });

    public async Task<object> Catalog() => new
    {
        accounts = await Query<object>("select id, name, tier from account order by tier",
            r => new { id = r.GetString(0), name = r.GetString(1), tier = r.GetString(2) }),
        skus = await Query<object>("select sku, name from sku order by sku",
            r => new { sku = r.GetString(0), name = r.GetString(1) }),
    };

    public async Task<object> Quote(string account, string sku, int quantity)
    {
        if (quantity < 1) throw new Refused("Quantity must be 1 or more.");
        var tier = await Scalar("select tier from account where id = $1", account) as string
            ?? throw new Refused("No such account.");
        var style = await Scalar("select style from sku where sku = $1", sku) as string
            ?? throw new Refused("No such item.");
        var price = await Sourced("price", style, tier);
        var stock = await Sourced("stock", sku, "");
        var waiting = (await OpenIssues())
            .Where(i => (i.Code == style && i.Tier == tier) || i.Code == sku)
            .Select(i => $"{i.ExternalId} is {i.Status}: {i.Reason}")
            .ToList();
        var discount = Rules.VolumeDiscount(quantity);
        return new
        {
            tier, listPrice = price.Amount, discountPercent = (int)(discount * 100),
            unitPrice = Math.Round(price.Amount * (1 - discount), 2, MidpointRounding.AwayFromZero),
            available = (int)stock.Amount, short_ = Math.Max(0, quantity - (int)stock.Amount),
            priceFrom = price.Source, stockFrom = stock.Source, waiting,
        };
    }

    private async Task<(decimal Amount, string Source)> Sourced(string kind, string code, string tier)
    {
        var rows = await Query(
            "select amount, version, run_id from current_value where kind = $1 and code = $2 and tier = $3",
            r => (r.GetDecimal(0), r.IsDBNull(2)
                ? $"Version {r.GetInt32(1)}, from before the first sync"
                : $"Version {r.GetInt32(1)}, written by run {r.GetInt32(2)}"),
            kind, code, tier);
        return rows.Count == 1 ? rows[0] : (0m, "never synced");
    }

    private async Task<bool> Known(string kind, string code) =>
        await Scalar($"select 1 from sku where {(kind == "price" ? "style" : "sku")} = $1", code) is not null;

    private async Task<Current?> CurrentValue(string kind, Row row) =>
        (await Query("select amount, version from current_value where kind = $1 and code = $2 and tier = $3",
            r => new Current(r.GetDecimal(0), r.GetInt32(1)), kind, row.Code, row.Tier)).FirstOrDefault();

    private static IssueRow ReadIssue(NpgsqlDataReader r) => new(
        r.GetInt32(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4), r.GetString(5),
        r.GetDecimal(6), r.GetInt32(7), r.GetInt32(8), r.GetString(9), r.GetString(10));

    private static NpgsqlCommand Command(NpgsqlConnection connection, string sql, params object[] args)
    {
        var command = new NpgsqlCommand(sql, connection);
        foreach (var arg in args) command.Parameters.Add(new NpgsqlParameter { Value = arg });
        return command;
    }

    private async Task Execute(string sql, params object[] args)
    {
        await using var connection = await db.OpenConnectionAsync();
        await using var command = Command(connection, sql, args);
        await command.ExecuteNonQueryAsync();
    }

    private async Task<object?> Scalar(string sql, params object[] args)
    {
        await using var connection = await db.OpenConnectionAsync();
        await using var command = Command(connection, sql, args);
        return await command.ExecuteScalarAsync();
    }

    private async Task<List<T>> Query<T>(string sql, Func<NpgsqlDataReader, T> read, params object[] args)
    {
        await using var connection = await db.OpenConnectionAsync();
        await using var command = Command(connection, sql, args);
        await using var reader = await command.ExecuteReaderAsync();
        var rows = new List<T>();
        while (await reader.ReadAsync()) rows.Add(read(reader));
        return rows;
    }
}
