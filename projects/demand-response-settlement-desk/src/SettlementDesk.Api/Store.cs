using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Npgsql;

namespace SettlementDesk;

public class Store(NpgsqlDataSource source, SimulatedMarket market)
{
    public static readonly DateOnly DeclarationDay = new(2026, 7, 15);
    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    decimal? _lateReading;

    public async Task<NpgsqlConnection> Open() => await source.OpenConnectionAsync();

    public async Task Reset()
    {
        await using var c = await Open();
        await using var tx = await c.BeginTransactionAsync();
        await c.Exec(Db.Script("schema.sql"));
        await c.Exec(Db.Script("seed.sql"));
        market.Reset();

        // The market's statement is built from the complete meter data. Site 4 gets the known mistake:
        // an earlier event day left in the baseline.
        foreach (var (siteId, keepEventDays) in new[] { (1, false), (2, false), (4, true) })
        {
            var s = await Settle(c, 1, siteId, keepEventDays);
            await c.Exec("insert into statements values (1,$1,$2,$3)", siteId, s.Mwh, s.Net);
        }
        var late = await c.Query("delete from meter_intervals where site_id = 2 and starts_at = timestamp '2026-07-14 15:00' returning kw",
            r => r.GetDecimal(0));
        _lateReading = late.Single();
        await Declare(c, "PJM-CAP");
        await tx.CommitAsync();
    }

    public static Task<List<ProgramRule>> Programs(NpgsqlConnection c) => c.Query(
        "select code,name,min_kw,max_notice_min,max_meter_interval_min,baseline_days,baseline_use,energy_price,capacity_price,penalty_rate from programs order by code desc",
        r => new ProgramRule(r.GetString(0), r.GetString(1), r.GetInt32(2), r.GetInt32(3), r.GetInt32(4), r.GetInt32(5), r.GetInt32(6),
            r.GetDecimal(7), r.GetDecimal(8), r.GetDecimal(9)));

    public static Task<List<Site>> Sites(NpgsqlConnection c) => c.Query(
        """
        select s.id,s.customer_id,c.name,c.share_pct,s.name,s.resource,s.zone,s.meter_id,s.utility_account,
               s.nameplate_kw,s.tested_kw,s.notice_min,s.meter_interval_min,s.emergency_permit
        from sites s join customers c on c.id = s.customer_id order by s.id
        """,
        r => new Site(r.GetInt32(0), r.GetInt32(1), r.GetString(2), r.GetDecimal(3), r.GetString(4), r.GetString(5), r.GetString(6),
            r.GetString(7), r.IsDBNull(8) ? null : r.GetString(8), r.GetInt32(9), r.GetInt32(10), r.GetInt32(11), r.GetInt32(12), r.GetBoolean(13)));

    public record Enrollment(int SiteId, string Program, string Status, int CommittedKw, string? Reference);

    public static Task<List<Enrollment>> Enrollments(NpgsqlConnection c) => c.Query(
        "select site_id,program_code,status,committed_kw,market_reference from enrollments order by site_id,program_code",
        r => new Enrollment(r.GetInt32(0), r.GetString(1), r.GetString(2), r.GetInt32(3), r.IsDBNull(4) ? null : r.GetString(4)));

    public record Position(int SiteId, string Site, string Customer, int CommittedKw, int OutageKw, int AvailableKw, int ShortfallKw, int? DeclaredKw, string Reasons);

    public static Task<List<Position>> Availability(NpgsqlConnection c, string program, DateOnly day) => c.Query(
        """
        with out_kw as (
          select site_id, sum(kw)::int as kw, string_agg(reason, '; ' order by id) as reasons
          from outages where day = $2 group by site_id),
        latest as (
          select l.site_id, l.kw from declaration_lines l
          where l.declaration_id = (select max(id) from declarations where program_code = $1 and day = $2))
        select s.id, s.name, c.name, e.committed_kw, coalesce(o.kw,0),
               greatest(least(e.committed_kw, s.tested_kw - coalesce(o.kw,0)), 0), latest.kw, coalesce(o.reasons,'')
        from enrollments e
        join sites s on s.id = e.site_id
        join customers c on c.id = s.customer_id
        left join out_kw o on o.site_id = s.id
        left join latest on latest.site_id = s.id
        where e.program_code = $1 and e.status = 'accepted'
        order by s.id
        """,
        r => new Position(r.GetInt32(0), r.GetString(1), r.GetString(2), r.GetInt32(3), r.GetInt32(4), r.GetInt32(5),
            r.GetInt32(3) - r.GetInt32(5), r.IsDBNull(6) ? null : r.GetInt32(6), r.GetString(7)),
        program, day);

    public async Task<string> Declare(NpgsqlConnection c, string program)
    {
        var reference = market.Declare();
        var id = (await c.Query("insert into declarations (program_code,day,market_reference) values ($1,$2,$3) returning id",
            r => r.GetInt32(0), program, DeclarationDay, reference)).Single();
        foreach (var p in await Availability(c, program, DeclarationDay))
            await c.Exec("insert into declaration_lines values ($1,$2,$3)", id, p.SiteId, p.AvailableKw);
        return reference;
    }

    async Task<(ProgramRule Rule, EventWindow Window, HashSet<DateOnly> EventDays)> Event(NpgsqlConnection c, int eventId)
    {
        var (code, window) = (await c.Query("select program_code,day,start_hour,end_hour from events where id = $1",
            r => (r.GetString(0), new EventWindow(r.GetFieldValue<DateOnly>(1), r.GetInt32(2), r.GetInt32(3))), eventId)).Single();
        var rule = (await Programs(c)).Single(p => p.Code == code);
        // 8 July was an earlier dispatch day, outside this settlement period.
        var eventDays = new HashSet<DateOnly> { window.Day, new(2026, 7, 8) };
        return (rule, window, eventDays);
    }

    static Task<List<Reading>> Readings(NpgsqlConnection c, int siteId) => c.Query(
        "select starts_at,kw from meter_intervals where site_id = $1 order by starts_at",
        r => new Reading(r.GetDateTime(0), r.GetDecimal(1)), siteId);

    async Task<Settlement> Settle(NpgsqlConnection c, int eventId, int siteId, bool keepEventDays)
    {
        var (rule, window, eventDays) = await Event(c, eventId);
        var site = (await Sites(c)).Single(s => s.Id == siteId);
        var committed = (await Enrollments(c)).Single(e => e.SiteId == siteId && e.Program == rule.Code).CommittedKw;
        return Calculator.Settle(rule, window, committed, site.SharePct, await Readings(c, siteId), eventDays, keepEventDays);
    }

    public record Line(int SiteId, string Site, string Customer, decimal SharePct, Settlement Result,
        decimal? StatementAmount, decimal? StatementMwh, decimal? Difference, string Finding);

    public async Task<int> Run(int eventId)
    {
        await using var c = await Open();
        await using var tx = await c.BeginTransactionAsync();
        var (rule, window, _) = await Event(c, eventId);
        var sites = await Sites(c);
        var statements = (await c.Query("select site_id,mwh,amount from statements where event_id = $1",
            r => (Site: r.GetInt32(0), Mwh: r.GetDecimal(1), Amount: r.GetDecimal(2)), eventId)).ToDictionary(x => x.Site);
        var lines = new List<Line>();
        var inputs = new StringBuilder(JsonSerializer.Serialize(rule, Json));
        var inEvent = await c.Query("select site_id from enrollments where program_code = $1 and status = 'accepted' and effective_from <= $2",
            r => r.GetInt32(0), rule.Code, window.Day);
        foreach (var e in (await Enrollments(c)).Where(e => e.Program == rule.Code && inEvent.Contains(e.SiteId)))
        {
            var site = sites.Single(s => s.Id == e.SiteId);
            var result = await Settle(c, eventId, e.SiteId, false);
            inputs.Append(JsonSerializer.Serialize(await Readings(c, e.SiteId), Json)).Append(e.CommittedKw);
            var has = statements.TryGetValue(e.SiteId, out var st);
            decimal? diff = has && result.Status == "calculated" ? st.Amount - result.Net : null;
            string finding;
            if (result.Status == "held") finding = $"Held: {result.Missing.Count} meter reading(s) missing. Nothing is paid on guessed data.";
            else if (!has) finding = "No line on the market statement for this site.";
            else if (Math.Abs(diff!.Value) < 1m) finding = "Matches the market statement.";
            else
            {
                var other = await Settle(c, eventId, e.SiteId, true);
                finding = other.Status == "calculated" && Math.Abs(other.Net - st.Amount) < 1m
                    ? "The statement matches only if the 8 Jul event day is counted as a baseline day. Load was cut that day, so it takes a normal day's place and their baseline is too low. Dispute it."
                    : "No known cause. Check the trace and dispute it.";
            }
            lines.Add(new(e.SiteId, site.Name, site.Customer, site.SharePct, result,
                has ? st.Amount : null, has ? st.Mwh : null, diff, finding));
        }
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(inputs.ToString())))[..12].ToLowerInvariant();
        var run = (await c.Query("insert into settlement_runs (event_id,input_hash) values ($1,$2) returning id", r => r.GetInt32(0), eventId, hash)).Single();
        foreach (var l in lines)
            await c.Exec("insert into settlement_lines values ($1,$2,$3,$4::jsonb)", run, l.SiteId, l.Result.Status, JsonSerializer.Serialize(l, Json));
        await tx.CommitAsync();
        return run;
    }

    public async Task<object> Latest(int eventId)
    {
        await using var c = await Open();
        var (rule, window, _) = await Event(c, eventId);
        var runs = await c.Query("select id,input_hash from settlement_runs where event_id = $1 order by id desc", r => (Id: r.GetInt32(0), Hash: r.GetString(1)), eventId);
        var lines = runs.Count == 0 ? [] : await c.Query("select detail::text from settlement_lines where run_id = $1 order by site_id",
            r => JsonSerializer.Deserialize<Line>(r.GetString(0), Json)!, runs[0].Id);
        var missing = (await c.Query("select 1 from meter_intervals where site_id = 2 and starts_at = timestamp '2026-07-14 15:00'", _ => 1)).Count == 0;
        return new
        {
            program = rule,
            window,
            run = runs.Count == 0 ? null : new { id = runs[0].Id, inputHash = runs[0].Hash, total = runs.Count },
            lines,
            sampleCsv = missing ? FormattableString.Invariant($"meter_id,starts_at,kw\nMTR-44018,2026-07-14 15:00,{_lateReading}") : null,
        };
    }
}
