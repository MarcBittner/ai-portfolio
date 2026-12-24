using System.Security.Cryptography;
using Dapper;
using Npgsql;
using OfferDesk.Domain;

namespace OfferDesk;

public sealed class DeskProblem(int status, string code, string message, IReadOnlyList<LineError>? lines = null) : Exception(message)
{
    public int Status => status;
    public string Code => code;
    public IReadOnlyList<LineError> Lines => lines ?? [];
}

public sealed record DealerRow(string Id, string Name, string City, string Region, string Mode, string LastResult);
public sealed record DeskHead(string Id, long Version, int Revision, string Bulletin, string Incoming, DateOnly AdDate);

public sealed class DeskStore(NpgsqlDataSource db, DeliveryQueue queue, SiteClient sites)
{
    public const int MaxDesks = 40;

    public sealed class State
    {
        public required DeskHead Head { get; init; }
        public required Bulletin Bulletin { get; init; }
        public required IReadOnlyList<DealerRow> Dealers { get; init; }
        public required IReadOnlyList<Vehicle> Vehicles { get; init; }
        public required IReadOnlyDictionary<(string, string), LiveOffer> Live { get; init; }
        public required IReadOnlyDictionary<(string, string), (string Fingerprint, string Reason)> Approvals { get; init; }
        public required IReadOnlyDictionary<(string, string), string> OpenJobs { get; init; }

        public IReadOnlyList<PlanRow> Plan(Bulletin? other = null, IReadOnlyList<Vehicle>? vehicles = null) => Planner.Build(other ?? Bulletin, Head.AdDate,
            Dealers.Select(d => new Dealer(d.Id, d.Name, d.City, d.Region)), vehicles ?? Vehicles,
            v => Live.GetValueOrDefault((v.DealerId, v.Stock), LiveOffer.Nothing),
            v => Approvals.TryGetValue((v.DealerId, v.Stock), out var a) ? a.Fingerprint : null);
    }

    public async Task CreateSchema()
    {
        await using var c = await db.OpenConnectionAsync();
        await c.ExecuteAsync(Db.File("schema.sql"));
    }

    // ---- desks ----

    public async Task<string> Create()
    {
        var id = Convert.ToHexString(RandomNumberGenerator.GetBytes(16)).ToLowerInvariant();
        await using var c = await db.OpenConnectionAsync();
        await using var tx = await c.BeginTransactionAsync();
        await c.ExecuteAsync("SELECT pg_advisory_xact_lock(58)", transaction: tx);
        await c.ExecuteAsync("DELETE FROM desk WHERE last_used < now() - interval '3 hours' OR id IN (SELECT id FROM desk ORDER BY last_used DESC OFFSET @keep)", new { keep = MaxDesks - 1 }, tx);
        await c.ExecuteAsync("INSERT INTO desk (id, version, revision, bulletin, incoming, ad_date) VALUES (@id, 1, 2, '', '', @day)", new { id, day = Seed.AdDate }, tx);
        await Fill(c, tx, id, 1);
        await tx.CommitAsync();
        return id;
    }

    public async Task Reset(string desk)
    {
        await using var c = await db.OpenConnectionAsync();
        await using var tx = await c.BeginTransactionAsync();
        // The version keeps climbing, so a write still on its way from before the reset is older than the new sample.
        var version = await c.ExecuteScalarAsync<long?>("UPDATE desk SET version = version + 1 WHERE id = @desk RETURNING version", new { desk }, tx) ?? throw Gone();
        await c.ExecuteAsync("DELETE FROM dealer WHERE desk = @desk", new { desk }, tx);
        await c.ExecuteAsync("DELETE FROM event WHERE desk = @desk", new { desk }, tx);
        await Fill(c, tx, desk, version);
        await tx.CommitAsync();
    }

    static async Task Fill(NpgsqlConnection c, NpgsqlTransaction tx, string desk, long version)
    {
        var data = Seed.Data;
        await c.ExecuteAsync("UPDATE desk SET revision = 2, bulletin = @now, incoming = @next, ad_date = @day WHERE id = @desk",
            new { desk, now = Seed.Revision2, next = Seed.Revision3, day = Seed.AdDate }, tx);
        await c.ExecuteAsync("INSERT INTO dealer (desk, id, name, city, region, mode) SELECT @desk, * FROM unnest(@ids, @names, @cities, @regions, @modes)", new
        {
            desk, ids = data.Dealers.Select(d => d.Id).ToArray(), names = data.Dealers.Select(d => d.Name).ToArray(),
            cities = data.Dealers.Select(d => d.City).ToArray(), regions = data.Dealers.Select(d => d.Region).ToArray(),
            modes = data.Dealers.Select(d => d.Id == "orchard-row" ? "halfway" : "normal").ToArray(),
        }, tx);
        await AddVehicles(c, tx, desk, data.Vehicles);
        var sheets = data.Vehicles.Select(v => data.Live.GetValueOrDefault((v.DealerId, v.Stock))).ToList();
        var args = new
        {
            desk, version, dealers = data.Vehicles.Select(v => v.DealerId).ToArray(), stocks = data.Vehicles.Select(v => v.Stock).ToArray(),
            sheets = sheets.Select(Sheets.Write).ToArray(), p = sheets.Select(s => s?.Price).ToArray(), f = sheets.Select(s => s?.Finance).ToArray(), l = sheets.Select(s => s?.Lease).ToArray(),
        };
        await c.ExecuteAsync("INSERT INTO site_offer (desk, dealer, stock, version, sheet) SELECT @desk, d, s, @version, t FROM unnest(@dealers, @stocks, @sheets) AS x(d, s, t)", args, tx);
        await c.ExecuteAsync("INSERT INTO known_offer SELECT @desk, * FROM unnest(@dealers, @stocks, @sheets, @p, @f, @l)", args, tx);
        await Say(c, tx, desk, "Bulletin revision 2 came in. The dealer sites still show revision 1.");
    }

    static Task AddVehicles(NpgsqlConnection c, NpgsqlTransaction tx, string desk, IReadOnlyCollection<Vehicle> cars) => c.ExecuteAsync("""
        INSERT INTO vehicle (desk, dealer, stock, vin, year, model, trim, msrp, price, gone)
        SELECT @desk, * FROM unnest(@dealers, @stocks, @vins, @years, @models, @trims, @msrps, @prices, @gones)
        ON CONFLICT (desk, dealer, stock) DO UPDATE SET vin = excluded.vin, year = excluded.year, model = excluded.model, trim = excluded.trim,
          msrp = excluded.msrp, price = excluded.price, gone = excluded.gone
        """, new
    {
        desk, dealers = cars.Select(v => v.DealerId).ToArray(), stocks = cars.Select(v => v.Stock).ToArray(), vins = cars.Select(v => v.Vin).ToArray(),
        years = cars.Select(v => v.Year).ToArray(), models = cars.Select(v => v.Model).ToArray(), trims = cars.Select(v => v.Trim).ToArray(),
        msrps = cars.Select(v => v.Msrp).ToArray(), prices = cars.Select(v => v.Price).ToArray(), gones = cars.Select(v => v.Gone).ToArray(),
    }, tx);

    static DeskProblem Gone() => new(404, "no_desk", "This desk no longer exists. A new one opens with the sample data.");

    static Task Say(NpgsqlConnection c, NpgsqlTransaction tx, string desk, string text) =>
        c.ExecuteAsync("INSERT INTO event (desk, text) VALUES (@desk, @text)", new { desk, text }, tx);

    // ---- reading ----

    public async Task<State> Load(string desk)
    {
        await using var c = await db.OpenConnectionAsync();
        await c.ExecuteAsync("UPDATE desk SET last_used = now() WHERE id = @desk AND last_used < now() - interval '1 minute'", new { desk });
        await using var tx = await c.BeginTransactionAsync(System.Data.IsolationLevel.RepeatableRead);
        return await Load(c, tx, desk);
    }

    static async Task<State> Load(NpgsqlConnection c, NpgsqlTransaction tx, string desk)
    {
        var arg = new { desk };
        var head = await c.QuerySingleOrDefaultAsync<DeskHead>("SELECT id, version, revision, bulletin, incoming, ad_date AS AdDate FROM desk WHERE id = @desk", arg, tx) ?? throw Gone();
        var live = await c.QueryAsync<(string Dealer, string Stock, string? Sheet, int? P, int? F, int? L)>("SELECT dealer, stock, sheet, last_price, last_finance, last_lease FROM known_offer WHERE desk = @desk", arg, tx);
        var approvals = await c.QueryAsync<(string Dealer, string Stock, string Fingerprint, string Reason)>("SELECT dealer, stock, fingerprint, reason FROM approval WHERE desk = @desk", arg, tx);
        var jobs = await c.QueryAsync<(string Dealer, string Stock, string State)>("SELECT dealer, stock, state FROM job WHERE desk = @desk AND state IN ('queued', 'sending', 'unconfirmed')", arg, tx);
        return new()
        {
            Head = head,
            Bulletin = BulletinFile.Parse(head.Bulletin).Bulletin!,
            Dealers = (await c.QueryAsync<DealerRow>("SELECT id, name, city, region, mode, last_result AS LastResult FROM dealer WHERE desk = @desk ORDER BY region DESC, name", arg, tx)).ToList(),
            Vehicles = (await c.QueryAsync<Vehicle>("SELECT dealer AS DealerId, stock, vin, year, model, trim, msrp, price, gone FROM vehicle WHERE desk = @desk ORDER BY dealer, stock", arg, tx)).ToList(),
            Live = live.ToDictionary(x => (x.Dealer, x.Stock), x => new LiveOffer(Sheets.Read(x.Sheet), x.P, x.F, x.L)),
            Approvals = approvals.ToDictionary(x => (x.Dealer, x.Stock), x => (x.Fingerprint, x.Reason)),
            OpenJobs = jobs.ToDictionary(x => (x.Dealer, x.Stock), x => x.State),
        };
    }

    public async Task<IReadOnlyList<(DateTime At, string Text)>> Events(string desk)
    {
        await using var c = await db.OpenConnectionAsync();
        return (await c.QueryAsync<(DateTime, string)>("SELECT at, text FROM event WHERE desk = @desk ORDER BY id DESC LIMIT 30", new { desk })).ToList();
    }

    // ---- changing ----

    /// <summary>One change at a time per desk, and only by someone who has seen the newest numbers.</summary>
    async Task<T> Change<T>(string desk, long seen, Func<NpgsqlConnection, NpgsqlTransaction, State, Task<(T Result, string Event)>> change, Action<T>? after = null)
    {
        await using var c = await db.OpenConnectionAsync();
        await using var tx = await c.BeginTransactionAsync();
        var version = await c.ExecuteScalarAsync<long?>("SELECT version FROM desk WHERE id = @desk FOR UPDATE", new { desk }, tx) ?? throw Gone();
        if (version != seen)
        {
            var last = await c.ExecuteScalarAsync<string>("SELECT text FROM event WHERE desk = @desk ORDER BY id DESC LIMIT 1", new { desk }, tx);
            throw new DeskProblem(409, "moved", $"Nothing was changed. The desk moved on since you loaded it: \"{last}\" The newest numbers are shown now. Check them and press again.");
        }
        var state = await Load(c, tx, desk);
        var (result, text) = await change(c, tx, state);
        await c.ExecuteAsync("UPDATE desk SET version = version + 1 WHERE id = @desk", new { desk }, tx);
        await Say(c, tx, desk, text);
        await tx.CommitAsync();
        after?.Invoke(result);
        return result;
    }

    /// <summary>Offers still waiting to be sent were worked out from the old input, so they are dropped.</summary>
    static Task DropQueued(NpgsqlConnection c, NpgsqlTransaction tx, string desk) =>
        c.ExecuteAsync("UPDATE job SET state = 'superseded' WHERE desk = @desk AND state = 'queued'", new { desk }, tx);

    public sealed record Sent(int Offers, int TakenDown, int Removed, IReadOnlyList<string> Dealers, IReadOnlyList<string> Skipped);

    public Task<Sent> Publish(string desk, long seen, bool takeDown, string? onlyDealer) => Change(desk, seen, async (c, tx, s) =>
    {
        if (onlyDealer is not null) Find(s, onlyDealer);
        var unknown = s.OpenJobs.Where(j => j.Value == "unconfirmed").Select(j => j.Key.Item1).ToHashSet();
        var wanted = s.Plan().Where(r => onlyDealer is null || r.Vehicle.DealerId == onlyDealer)
            .Where(r => r.State is RowState.Ready or RowState.Gone || (takeDown && r.TakeDown))
            .Where(r => !s.OpenJobs.ContainsKey((r.Vehicle.DealerId, r.Vehicle.Stock))).ToList();
        var skipped = s.Dealers.Where(d => unknown.Contains(d.Id) && (onlyDealer is null || onlyDealer == d.Id)).Select(d => d.Name).ToList();
        var send = wanted.Where(r => !unknown.Contains(r.Vehicle.DealerId)).ToList();
        if (send.Count == 0)
            throw skipped.Count > 0
                ? new DeskProblem(409, "read_back_first", $"{string.Join(", ", skipped)} did not confirm the last delivery. Read the site back first.")
                : new DeskProblem(409, "nothing", "There is nothing to publish. Every cleared offer is already live.");
        await Enqueue(c, tx, desk, s.Head.Version + 1, send.Select(r => (r.Vehicle.DealerId, r.Vehicle.Stock, Wanted(r))));
        var result = new Sent(send.Count(r => r.State == RowState.Ready), send.Count(r => r.State == RowState.Held), send.Count(r => r.State == RowState.Gone),
            send.Select(r => r.Vehicle.DealerId).Distinct().ToList(), skipped);
        return (result, $"Published revision {s.Head.Revision}: {result.Offers} new offers, {result.TakenDown} taken down, {result.Removed} removed, {result.Dealers.Count} dealer sites.");
    }, r => { foreach (var d in r.Dealers) queue.Wake(desk, d); });

    static OfferSheet? Wanted(PlanRow r) => r.State switch
    {
        RowState.Gone => null,
        RowState.Held => OfferSheet.CallForPrice,
        _ => r.Next,
    };

    static async Task Enqueue(NpgsqlConnection c, NpgsqlTransaction tx, string desk, long version, IEnumerable<(string Dealer, string Stock, OfferSheet? Sheet)> offers)
    {
        var list = offers.ToList();
        await c.ExecuteAsync("INSERT INTO job (desk, dealer, stock, version, sheet, state) SELECT @desk, d, s, @version, t, 'queued' FROM unnest(@dealers, @stocks, @sheets) AS x(d, s, t)",
            new { desk, version, dealers = list.Select(o => o.Dealer).ToArray(), stocks = list.Select(o => o.Stock).ToArray(), sheets = list.Select(o => Sheets.Write(o.Sheet)).ToArray() }, tx);
    }

    public sealed record Finished(int AlreadyLive, int SentAgain, int Dropped);

    /// <summary>
    /// Settles a delivery that got no answer. The site is asked what it holds. What arrived is confirmed and not sent again.
    /// What did not arrive is written once more under a higher version, which also shuts out the old write if it turns up late.
    /// If the numbers changed in the meantime the old offer is dropped and the site keeps what it has until the next publish.
    /// </summary>
    public async Task<Finished> Finish(string desk, string dealer)
    {
        Find(await Load(desk), dealer);
        var holds = await sites.Read(desk, dealer) ?? throw new DeskProblem(424, "site_down", "The dealer site does not answer, so what it shows is still unknown. Try again when it is back.");
        var onSite = holds.ToDictionary(o => o.Stock);
        await using var c = await db.OpenConnectionAsync();
        await using var tx = await c.BeginTransactionAsync();
        var version = await c.ExecuteScalarAsync<long?>("SELECT version FROM desk WHERE id = @desk FOR UPDATE", new { desk }, tx) ?? throw Gone();
        var jobs = (await c.QueryAsync<(long Id, string Stock, long Version, string? Sheet)>(
            "SELECT id, stock, version, sheet FROM job WHERE desk = @desk AND dealer = @dealer AND state = 'unconfirmed'", new { desk, dealer }, tx)).ToList();
        if (jobs.Count == 0) throw new DeskProblem(409, "nothing", "Nothing is open for this dealer. Its site already confirmed everything.");
        var missing = new List<(long Id, string Stock, OfferSheet? Sheet)>();
        foreach (var j in jobs)
        {
            var site = onSite.GetValueOrDefault(j.Stock);
            var arrived = site is not null && site.Version >= j.Version;
            await c.ExecuteAsync("UPDATE job SET state = @state WHERE id = @Id", new { j.Id, state = arrived ? "confirmed" : "superseded" }, tx);
            await Known.Set(c, tx, desk, dealer, j.Stock, site?.Sheet);
            if (!arrived) missing.Add((j.Id, j.Stock, Sheets.Read(j.Sheet)));
        }
        var plan = (await Load(c, tx, desk)).Plan().Where(r => r.Vehicle.DealerId == dealer).ToDictionary(r => r.Vehicle.Stock);
        bool Still(string stock, OfferSheet? sheet) => plan.TryGetValue(stock, out var r) && (r.State is RowState.Ready or RowState.Gone || r.TakeDown) && Wanted(r) == sheet;
        var again = missing.Where(m => Still(m.Stock, m.Sheet)).ToList();
        var dropped = missing.Except(again).ToList();
        await Enqueue(c, tx, desk, version + 1, again.Select(m => (dealer, m.Stock, m.Sheet)).Concat(dropped.Select(m => (dealer, m.Stock, onSite.GetValueOrDefault(m.Stock)?.Sheet))));
        var result = new Finished(jobs.Count - missing.Count, again.Count, dropped.Count);
        var text = $"Read back: {result.AlreadyLive} were already live and not sent again, {result.SentAgain} sent now" + (result.Dropped > 0 ? $", {result.Dropped} dropped because the numbers changed." : ".");
        await c.ExecuteAsync("UPDATE desk SET version = version + 1 WHERE id = @desk", new { desk }, tx);
        var name = await c.QuerySingleAsync<string>("UPDATE dealer SET last_result = @text WHERE desk = @desk AND id = @dealer RETURNING name", new { desk, dealer, text }, tx);
        await Say(c, tx, desk, $"{name}: {text}");
        await tx.CommitAsync();
        queue.Wake(desk, dealer);
        return result;
    }

    public Task<bool> ApplyBulletin(string desk, long seen, string text) => Change(desk, seen, async (c, tx, s) =>
    {
        ParseBulletin(text);
        if (Clean(text) == Clean(s.Head.Bulletin)) throw new DeskProblem(409, "same", "This is the bulletin already in force. Nothing to apply.");
        await DropQueued(c, tx, desk);
        await c.ExecuteAsync("UPDATE desk SET revision = revision + 1, bulletin = @text, incoming = CASE WHEN @used THEN '' ELSE incoming END WHERE id = @desk",
            new { desk, text, used = Clean(text) == Clean(s.Head.Incoming) }, tx);
        return (true, $"Bulletin revision {s.Head.Revision + 1} applied.");
    });

    static string Clean(string text) => text.Replace("\r", "").Trim();

    public static Bulletin ParseBulletin(string? text)
    {
        var (b, errors) = BulletinFile.Parse(text ?? "");
        return b ?? throw new DeskProblem(422, "bad_bulletin", "The bulletin was not applied. Fix these lines first.", errors);
    }

    public Task<bool> SetDate(string desk, long seen, DateOnly day) => Change(desk, seen, async (c, tx, _) =>
    {
        if (day.Year is < 2020 or > 2040) throw new DeskProblem(422, "bad_date", "Pick a date between 2020 and 2040.");
        await DropQueued(c, tx, desk);
        await c.ExecuteAsync("UPDATE desk SET ad_date = @day WHERE id = @desk", new { desk, day }, tx);
        return (true, $"Advertising date set to {day:yyyy-MM-dd}.");
    });

    public Task<bool> Correct(string desk, long seen, string dealer, string stock, string vin, decimal msrp, decimal price) => Change(desk, seen, async (c, tx, s) =>
    {
        var v = Find(s, dealer, stock);
        if (msrp is < 1 or > 1_000_000 || price is < 1 or > 1_000_000) throw new DeskProblem(422, "bad_amount", "MSRP and dealer price must be between $1 and $1,000,000.");
        vin = vin.Trim().ToUpperInvariant();
        if (vin.Length > 20) throw new DeskProblem(422, "bad_vin", "A VIN has 17 characters.");
        (msrp, price) = (decimal.Round(msrp, 2), decimal.Round(price, 2));
        if ((v.Vin, v.Msrp, v.Price) == (vin, msrp, price)) throw new DeskProblem(409, "same", "Nothing was changed. The feed row already has these values.");
        await DropQueued(c, tx, desk);
        await c.ExecuteAsync("UPDATE vehicle SET vin = @vin, msrp = @msrp, price = @price WHERE desk = @desk AND dealer = @dealer AND stock = @stock", new { desk, dealer, stock, vin, msrp, price }, tx);
        return (true, $"Feed row {v.Stock} corrected.");
    });

    /// <summary>The other lots lose the vehicle, so their offers come off the site with the next publish.</summary>
    public Task<bool> KeepAt(string desk, long seen, string dealer, string stock) => Change(desk, seen, async (c, tx, s) =>
    {
        var v = Find(s, dealer, stock);
        await DropQueued(c, tx, desk);
        var n = await c.ExecuteAsync("UPDATE vehicle SET gone = true WHERE desk = @desk AND vin = @Vin AND NOT gone AND NOT (dealer = @dealer AND stock = @stock)", new { desk, v.Vin, dealer, stock }, tx);
        if (n == 0) throw new DeskProblem(409, "nothing", "No other dealer lists this VIN any more.");
        return (true, $"Stock {v.Stock} confirmed at {Find(s, dealer).Name}. The other listing is off.");
    });

    public Task<bool> Approve(string desk, long seen, string dealer, string stock, string reason) => Change(desk, seen, async (c, tx, s) =>
    {
        Find(s, dealer, stock);
        reason = reason.Trim();
        if (reason.Length is < 5 or > 200) throw new DeskProblem(422, "reason", "Write a reason of 5 to 200 characters. It stays in the history.");
        var row = s.Plan().Single(r => r.Vehicle.DealerId == dealer && r.Vehicle.Stock == stock);
        if (row.State != RowState.Held) throw new DeskProblem(409, "not_held", "This offer is not on hold.");
        if (row.Holds.FirstOrDefault(h => !h.CanApprove) is { } hard) throw new DeskProblem(422, "cannot_approve", $"This cannot be approved, only corrected. {hard.Why}");
        await c.ExecuteAsync("INSERT INTO approval VALUES (@desk, @dealer, @stock, @Fingerprint, @reason) ON CONFLICT (desk, dealer, stock) DO UPDATE SET fingerprint = excluded.fingerprint, reason = excluded.reason",
            new { desk, dealer, stock, row.Fingerprint, reason }, tx);
        return (true, $"Stock {stock} approved: {reason}");
    });

    public static (IReadOnlyList<Vehicle> Next, int Added, int Changed, int Dropped, int Before) MergeFeed(State s, string dealer, string? text)
    {
        Find(s, dealer);
        var (cars, errors) = InventoryFile.Parse(dealer, text ?? "");
        if (errors.Count > 0) throw new DeskProblem(422, "bad_feed", "The feed was not loaded. Fix these lines first.", errors);
        var had = s.Vehicles.Where(v => v.DealerId == dealer).ToDictionary(v => v.Stock);
        var active = had.Values.Where(v => !v.Gone).ToList();
        var stocks = cars.Select(v => v.Stock).ToHashSet();
        var lost = active.Where(v => !stocks.Contains(v.Stock)).ToList();
        var added = cars.Count(v => !had.TryGetValue(v.Stock, out var o) || o.Gone);
        var changed = cars.Count(v => had.TryGetValue(v.Stock, out var o) && !o.Gone && o != v);
        IReadOnlyList<Vehicle> next = [.. s.Vehicles.Where(v => v.DealerId != dealer), .. had.Values.Where(v => v.Gone && !stocks.Contains(v.Stock)), .. lost.Select(v => v with { Gone = true }), .. cars];
        return (next, added, changed, lost.Count, active.Count);
    }

    public static bool LooksCutOff(int dropped, int before) => dropped * 10 > before * 3;

    public Task<bool> ApplyFeed(string desk, long seen, string dealer, string? text, bool confirmDrop) => Change(desk, seen, async (c, tx, s) =>
    {
        var m = MergeFeed(s, dealer, text);
        if (LooksCutOff(m.Dropped, m.Before) && !confirmDrop)
            throw new DeskProblem(409, "feed_cut_off", $"This feed would take {m.Dropped} of {m.Before} vehicles off the site. That is usually a file that was cut off. Tick the box if they are really sold.");
        await DropQueued(c, tx, desk);
        await AddVehicles(c, tx, desk, m.Next.Where(v => v.DealerId == dealer).ToList());
        return (true, $"{Find(s, dealer).Name} feed loaded: {m.Added} new, {m.Changed} changed, {m.Dropped} gone.");
    });

    public async Task SetSite(string desk, string dealer, string mode)
    {
        if (!DealerSites.Modes.Contains(mode)) throw new DeskProblem(422, "bad_mode", "Unknown site behaviour.");
        await using var c = await db.OpenConnectionAsync();
        if (await c.ExecuteAsync("UPDATE dealer SET mode = @mode WHERE desk = @desk AND id = @dealer", new { desk, dealer, mode }) == 0)
            throw new DeskProblem(404, "no_dealer", "No such dealer.");
    }

    public static DealerRow Find(State s, string dealer) => s.Dealers.FirstOrDefault(d => d.Id == dealer) ?? throw new DeskProblem(404, "no_dealer", "No such dealer.");
    public static Vehicle Find(State s, string dealer, string stock) =>
        s.Vehicles.FirstOrDefault(v => v.DealerId == dealer && v.Stock == stock) ?? throw new DeskProblem(404, "no_vehicle", "No such stock number at this dealer.");
}
