using System.Diagnostics;
using Desk.Domain;
using Npgsql;

namespace Desk.Data;

public class Refused(string message) : Exception(message);

public class Store(NpgsqlDataSource db)
{
    private static readonly string[] Escalation = ["SRE on call", "SRE lead", "VP of Software Engineering"];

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

    private async Task Run(string sql, params object?[] args)
    {
        await using var cmd = Command(sql, args);
        await cmd.ExecuteNonQueryAsync();
    }

    private NpgsqlCommand Command(string sql, object?[] args)
    {
        var cmd = db.CreateCommand(sql);
        foreach (var arg in args) cmd.Parameters.Add(new NpgsqlParameter { Value = arg ?? DBNull.Value });
        return cmd;
    }

    private async Task<List<Dictionary<string, object?>>> Query(string sql, params object?[] args)
    {
        await using var cmd = Command(sql, args);
        await using var reader = await cmd.ExecuteReaderAsync();
        var rows = new List<Dictionary<string, object?>>();
        while (await reader.ReadAsync())
        {
            var row = new Dictionary<string, object?>();
            for (var i = 0; i < reader.FieldCount; i++)
                row[reader.GetName(i)] = await reader.IsDBNullAsync(i) ? null : reader.GetValue(i);
            rows.Add(row);
        }
        return rows;
    }

    public async Task Reset()
    {
        // One command, so readers never see a half-built database.
        var schema = await File.ReadAllTextAsync(Path.Combine(AppContext.BaseDirectory, "Data", "schema.sql"));
        await Run(schema + Seed.Sql + "insert into checkpoint(seq, at, rows, fingerprint) select coalesce((select max(seq) from med_order_journal), 0), clock_timestamp(), f.rows, f.print from (" + Fingerprint + "med_order) f;");
    }

    public async Task<object> Services()
    {
        var rows = await Query("""
            with last as (select max(at) as at from slo_bucket)
            select s.id, s.name, s.product, s.target, s.indicator,
              sum(b.good)  filter (where b.at > l.at - interval '5 minutes')  g5,  sum(b.total) filter (where b.at > l.at - interval '5 minutes')  t5,
              sum(b.good)  filter (where b.at > l.at - interval '30 minutes') g30, sum(b.total) filter (where b.at > l.at - interval '30 minutes') t30,
              sum(b.good)  filter (where b.at > l.at - interval '1 hour')     g1,  sum(b.total) filter (where b.at > l.at - interval '1 hour')     t1,
              sum(b.good)  filter (where b.at > l.at - interval '6 hours')    g6,  sum(b.total) filter (where b.at > l.at - interval '6 hours')    t6,
              sum(b.good) gm, sum(b.total) tm,
              (select i.id from incident i where i.service_id = s.id and i.closed_at is null limit 1) incident
            from service s join slo_bucket b on b.service_id = s.id cross join last l
            group by s.id order by s.position
            """);
        return rows.Select(r =>
        {
            Window W(string k) => new(Convert.ToInt64(r["g" + k] ?? 0L), Convert.ToInt64(r["t" + k] ?? 0L));
            var a = BurnRate.Assess((double)r["target"]!, W("5"), W("30"), W("1"), W("6"), W("m"));
            return new
            {
                id = r["id"], name = r["name"], product = r["product"], target = r["target"], indicator = r["indicator"],
                decision = a.Decision.ToString(), burn1h = a.Burn1h, burn6h = a.Burn6h, budgetLeft = a.BudgetLeft,
                reason = a.Reason, incident = r["incident"],
            };
        }).ToList();
    }

    public async Task Page(string serviceId)
    {
        var service = (await Query("select name from service where id = $1", serviceId)).FirstOrDefault()
            ?? throw new Refused("No such service.");
        if ((await Query("select 1 from incident where service_id = $1 and closed_at is null", serviceId)).Count > 0)
            throw new Refused("An incident is already open for this service.");
        var row = await Query("insert into incident(service_id, title) values ($1, $2) returning id",
            serviceId, $"{service["name"]}: error budget burning fast");
        await Log((int)row[0]["id"]!, $"Paged {Escalation[0]}");
    }

    private Task Log(int incident, string text) => Run("insert into incident_event(incident_id, text) values ($1, $2)", incident, text);

    private async Task<Dictionary<string, object?>> Open(int id)
    {
        var row = (await Query("select * from incident where id = $1", id)).FirstOrDefault() ?? throw new Refused("No such incident.");
        return row["closed_at"] is null ? row : throw new Refused("This incident is closed.");
    }

    public async Task Acknowledge(int id)
    {
        var row = await Open(id);
        if (row["acked_by"] is not null) throw new Refused("Already acknowledged.");
        var who = Escalation[(int)row["level"]!];
        await Run("update incident set acked_by = $2 where id = $1", id, who);
        await Log(id, $"Acknowledged by {who}");
    }

    public async Task Escalate(int id)
    {
        var row = await Open(id);
        var next = (int)row["level"]! + 1;
        if (next >= Escalation.Length) throw new Refused("Already at the top of the escalation chain.");
        await Run("update incident set level = $2, acked_by = null where id = $1", id, next);
        await Log(id, $"Escalated to {Escalation[next]}");
    }

    public async Task<object> Close(int id, Review review)
    {
        var row = await Open(id);
        var missing = new List<string>();
        if (row["acked_by"] is null) missing.Add("an acknowledgement");
        if (string.IsNullOrWhiteSpace(review.Impact)) missing.Add("resident impact");
        if (string.IsNullOrWhiteSpace(review.RootCause)) missing.Add("root cause");
        if (string.IsNullOrWhiteSpace(review.Action)) missing.Add("action item");
        if (string.IsNullOrWhiteSpace(review.Owner)) missing.Add("action owner");
        if (!DateOnly.TryParse(review.Due, out var due)) missing.Add("due date");
        if (missing.Count > 0) throw new Refused($"The review cannot close without {string.Join(", ", missing)}.");

        var names = (await Query("select name from resident")).Select(r => (string)r["name"]!).ToList();
        var impact = PhiScrubber.Scrub(review.Impact, names);
        var cause = PhiScrubber.Scrub(review.RootCause, names);
        var action = PhiScrubber.Scrub(review.Action, names);
        var owner = PhiScrubber.Scrub(review.Owner, names);
        await Run("""
            update incident set impact = $2, root_cause = $3, action = $4, action_owner = $5, action_due = $6, closed_at = now()
            where id = $1
            """, id, impact.Text, cause.Text, action.Text, owner.Text, due);
        var removed = impact.Removed.Concat(cause.Removed).Concat(action.Removed).Concat(owner.Removed).ToList();
        await Log(id, removed.Count == 0 ? "Review published" : $"Review published; {removed.Count} PHI items removed before saving");
        return new { removed };
    }

    public async Task<object> Incidents()
    {
        var incidents = await Query("select * from incident order by closed_at is not null, id desc");
        var events = await Query("select incident_id, at, text from incident_event order by id");
        return incidents.Select(i => new
        {
            id = i["id"], title = i["title"], pagedTo = Escalation[(int)i["level"]!], ackedBy = i["acked_by"],
            closed = i["closed_at"] is not null, impact = i["impact"], rootCause = i["root_cause"], action = i["action"],
            owner = i["action_owner"], due = i["action_due"] is DateTime d ? d.ToString("yyyy-MM-dd") : i["action_due"]?.ToString(),
            events = events.Where(e => (int)e["incident_id"]! == (int)i["id"]!).Select(e => new { at = e["at"], text = e["text"] }),
        }).ToList();
    }

    private const string Fingerprint =
        "select count(*)::int as rows, coalesce(md5(string_agg(concat_ws('|', id, resident_id, medication, dose, due, active), ';' order by id)), '') as print from ";

    private async Task TakeCheckpoint()
    {
        var now = (await Query(Fingerprint + "med_order"))[0];
        await Run("delete from checkpoint");
        await Run("""
            insert into checkpoint(seq, at, rows, fingerprint)
            select coalesce(max(seq), 0), clock_timestamp(), $1, $2 from med_order_journal
            """, now["rows"], now["print"]);
    }

    public async Task BadDeploy()
    {
        var mark = (await Query("select fingerprint from checkpoint"))[0];
        var live = (await Query(Fingerprint + "med_order"))[0];
        if ((string)live["print"]! != (string)mark["fingerprint"]!) throw new Refused("The bad release already ran. Restore first, or reset the data.");
        await TakeCheckpoint();
        await Run("delete from med_order where due = '08:00'");
        await Run("update med_order set dose = '0 mg' where due = '12:00'");
    }

    public async Task Restore()
    {
        var mark = (await Query("select * from checkpoint"))[0];
        var watch = Stopwatch.StartNew();
        await Run("drop table if exists med_order_restored");
        await Run("create table med_order_restored (like med_order including all)");
        await Run("""
            insert into med_order_restored
            select (jsonb_populate_record(null::med_order, image)).* from (
              select distinct on (order_id) order_id, op, image from med_order_journal where seq <= $1 order by order_id, seq desc
            ) latest where op <> 'D'
            """, mark["seq"]);
        var copy = (await Query(Fingerprint + "med_order_restored"))[0];
        await Run("update checkpoint set restored_ms = $1, restored_rows = $2, matches = $3, swapped = false",
            (int)watch.ElapsedMilliseconds, copy["rows"], (string)copy["print"]! == (string)mark["fingerprint"]!);
    }

    public async Task Swap()
    {
        var mark = (await Query("select * from checkpoint"))[0];
        if (mark["matches"] is not true || (bool)mark["swapped"]!) throw new Refused("Only a restored copy that matches can be swapped in.");
        await using var connection = await db.OpenConnectionAsync();
        await using var tx = await connection.BeginTransactionAsync();
        await using var cmd = new NpgsqlCommand("""
            delete from med_order where id not in (select id from med_order_restored);
            insert into med_order select * from med_order_restored
              on conflict (id) do update set resident_id = excluded.resident_id, medication = excluded.medication,
                dose = excluded.dose, due = excluded.due, active = excluded.active;
            update checkpoint set swapped = true;
            """, connection, tx);
        await cmd.ExecuteNonQueryAsync();
        await tx.CommitAsync();
    }

    public async Task<object> Recovery()
    {
        var mark = (await Query("select * from checkpoint"))[0];
        var live = (await Query(Fingerprint + "med_order"))[0];
        var orders = await Query("""
            select o.id, r.name as resident, r.community, o.medication, o.dose, o.due
            from med_order o join resident r on r.id = o.resident_id order by o.due, r.name
            """);
        return new
        {
            liveRows = live["rows"],
            liveMatches = (string)live["print"]! == (string)mark["fingerprint"]!,
            checkpointRows = mark["rows"],
            restoredMs = mark["restored_ms"],
            restoredRows = mark["restored_rows"],
            matches = mark["matches"],
            swapped = mark["swapped"],
            rtoMinutes = 30,
            orders,
        };
    }

    public Task<List<Dictionary<string, object?>>> Tasks() => Query("select * from ops_task order by owner desc, per_month * minutes desc");

    public async Task SetReady(int id, string item)
    {
        if (item is not ("runbook" or "alert" or "access")) throw new Refused("Unknown checklist item.");
        await Run($"update ops_task set {item} = not {item} where id = $1 and owner <> 'SRE'", id);
    }

    public async Task HandOver(int id)
    {
        var task = (await Query("select * from ops_task where id = $1", id)).FirstOrDefault() ?? throw new Refused("No such task.");
        var missing = new[] { "runbook", "alert", "access" }.Where(k => !(bool)task[k]!).ToList();
        if (missing.Count > 0) throw new Refused($"SRE cannot take this yet. Missing: {string.Join(", ", missing)}.");
        await Run("update ops_task set owner = 'SRE' where id = $1", id);
    }
}

public record Review(string? Impact, string? RootCause, string? Action, string? Owner, string? Due);
