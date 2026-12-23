using Dapper;
using Npgsql;

namespace CardCustody.Api;

public partial class Store
{
    private const int MaxCards = 5000;

    private static string[] Clean(IEnumerable<string>? serials)
    {
        var list = (serials ?? []).Select(Rules.Normalize).Where(s => s.Length > 0).Distinct().Order().ToArray();
        if (list.Length == 0) throw new Refused("Scan at least one card.");
        if (list.Length > Rules.MaxScan) throw new Refused($"Scan at most {Rules.MaxScan} cards at a time.");
        return list;
    }

    private static string Who(string? name)
    {
        var n = (name ?? "").Trim();
        return n.Length is > 0 and <= 60 ? n : throw new Refused("Enter your name (60 characters at most).");
    }

    private static async Task RequireLocation(NpgsqlConnection c, int id)
    {
        if (!await c.ExecuteScalarAsync<bool>("SELECT EXISTS (SELECT 1 FROM locations WHERE id = @id)", new { id }))
            throw new Refused("Unknown location.");
    }

    private static async Task<Dictionary<string, CardState>> Lock(NpgsqlConnection c, string[] serials) =>
        (await c.QueryAsync<CardState>("""
            SELECT c.serial, c.status, c.location_id, c.transfer_id, l.name AS location
            FROM cards c LEFT JOIN locations l ON l.id = c.location_id
            WHERE c.serial = ANY(@serials) ORDER BY c.serial FOR UPDATE OF c
            """, new { serials })).ToDictionary(x => x.Serial);

    private static void Check(CardAction action, string[] serials, Dictionary<string, CardState> cards, int locationId, int? transferId = null)
    {
        var problems = serials
            .Select(s => new { s, why = Rules.Problem(action, s, cards.GetValueOrDefault(s), locationId, transferId) })
            .Where(x => x.why is not null)
            .Select(x => new Problem(x.s, x.why!))
            .ToList();
        if (problems.Count > 0) throw new Refused("Nothing was saved. Remove these cards and try again.", problems);
    }

    /// <summary>Check without saving, so the scan list can flag a card as soon as it is scanned.</summary>
    public async Task<IReadOnlyList<Problem>> Inspect(CardAction action, IEnumerable<string> serials, int locationId, int? transferId)
    {
        var list = Clean(serials);
        await using var c = await db.OpenConnectionAsync();
        await using var tx = await c.BeginTransactionAsync();
        var cards = await Lock(c, list);
        return list.Select(s => new Problem(s, Rules.Problem(action, s, cards.GetValueOrDefault(s), locationId, transferId) ?? "")).Where(p => p.Reason != "").ToList();
    }

    public async Task<int> Receive(int locationId, IEnumerable<string>? serials, string? actor)
    {
        var (list, who) = (Clean(serials), Who(actor));
        await using var c = await db.OpenConnectionAsync();
        await using var tx = await c.BeginTransactionAsync();
        await RequireLocation(c, locationId);
        var cards = await Lock(c, list);
        Check(CardAction.Receive, list, cards, locationId);
        if (await c.ExecuteScalarAsync<int>("SELECT count(*)::int FROM cards") + list.Length > MaxCards)
            throw new Refused("The demo database is full. Press Reset sample data.");
        // A second person receiving the same new barcode blocks here, then matches no row.
        var saved = await c.ExecuteAsync("""
            INSERT INTO cards (serial, status, location_id) SELECT unnest(@list), 'in_stock', @locationId
            ON CONFLICT (serial) DO UPDATE SET status = 'in_stock', location_id = @locationId, transfer_id = NULL
              WHERE cards.status = 'missing'
            """, new { list, locationId });
        if (saved != list.Length) throw new Refused("Someone else just saved one of these cards. Scan again.");
        await Log(c, list, "received", null, locationId, null, who, null);
        await tx.CommitAsync();
        return list.Length;
    }

    public async Task<int> Dispatch(int fromId, int toId, IEnumerable<string>? serials, string? actor)
    {
        var (list, who) = (Clean(serials), Who(actor));
        if (fromId == toId) throw new Refused("Pick a different destination.");
        await using var c = await db.OpenConnectionAsync();
        await using var tx = await c.BeginTransactionAsync();
        await RequireLocation(c, fromId);
        await RequireLocation(c, toId);
        Check(CardAction.Dispatch, list, await Lock(c, list), fromId);
        var id = await c.ExecuteScalarAsync<int>("INSERT INTO transfers (from_id, to_id, sent_by) VALUES (@fromId, @toId, @who) RETURNING id", new { fromId, toId, who });
        await c.ExecuteAsync("UPDATE cards SET status = 'in_transit', location_id = NULL, transfer_id = @id WHERE serial = ANY(@list)", new { id, list });
        await Log(c, list, "dispatched", fromId, toId, id, who, null);
        await tx.CommitAsync();
        return id;
    }

    /// <summary>Closes the transfer: scanned cards enter stock, the rest are recorded as missing.</summary>
    public async Task<(int Arrived, string[] Missing)> CheckIn(int transferId, IEnumerable<string>? serials, string? actor)
    {
        var (list, who) = (Clean(serials), Who(actor));
        await using var c = await db.OpenConnectionAsync();
        await using var tx = await c.BeginTransactionAsync();
        var t = await c.QuerySingleOrDefaultAsync<(int FromId, int ToId, string Status)?>(
            "SELECT from_id, to_id, status FROM transfers WHERE id = @transferId FOR UPDATE", new { transferId });
        if (t is null) throw new Refused("Unknown transfer.");
        var (fromId, toId, status) = t.Value;
        if (status != "open") throw new Refused("This transfer is already checked in.");
        Check(CardAction.CheckIn, list, await Lock(c, list), toId, transferId);
        var missing = (await c.QueryAsync<string>(
            "UPDATE cards SET status = 'missing' WHERE transfer_id = @transferId AND status = 'in_transit' AND NOT serial = ANY(@list) RETURNING serial",
            new { transferId, list })).Order().ToArray();
        await c.ExecuteAsync("UPDATE cards SET status = 'in_stock', location_id = @toId WHERE serial = ANY(@list)", new { toId, list });
        await Log(c, list, "arrived", fromId, toId, transferId, who, null);
        if (missing.Length > 0) await Log(c, missing, "missing", fromId, toId, transferId, who, "not in the delivery");
        await c.ExecuteAsync("UPDATE transfers SET status = @s, received_at = now() WHERE id = @transferId",
            new { s = missing.Length > 0 ? "short" : "received", transferId });
        await tx.CommitAsync();
        return (list.Length, missing);
    }

    public async Task<int> Destroy(int locationId, IEnumerable<string>? serials, string? actor, string? witness, string? reason)
    {
        var (list, who) = (Clean(serials), Who(actor));
        var w = (witness ?? "").Trim();
        var why = (reason ?? "").Trim();
        if (w.Length is 0 or > 60) throw new Refused("A witness must be named.");
        if (string.Equals(w, who, StringComparison.OrdinalIgnoreCase)) throw new Refused("The witness must be a second person.");
        if (why.Length is 0 or > 200) throw new Refused("Give a reason (200 characters at most).");
        await using var c = await db.OpenConnectionAsync();
        await using var tx = await c.BeginTransactionAsync();
        await RequireLocation(c, locationId);
        Check(CardAction.Destroy, list, await Lock(c, list), locationId);
        await c.ExecuteAsync("UPDATE cards SET status = 'destroyed', location_id = NULL, transfer_id = NULL WHERE serial = ANY(@list)", new { list });
        await Log(c, list, "destroyed", locationId, null, null, who, $"{why} (witness: {w})");
        await tx.CommitAsync();
        return list.Length;
    }

    /// <summary>Barcodes a visitor can use for the action when there is no printed stock to hand.</summary>
    public async Task<IEnumerable<string>> Samples(CardAction action, int locationId, int? transferId)
    {
        await using var c = await db.OpenConnectionAsync();
        if (action == CardAction.Receive)
        {
            var next = await c.ExecuteScalarAsync<int>("SELECT coalesce(max(substring(serial from 4)::int), 0) + 1 FROM cards");
            return Enumerable.Range(next, 3).Select(n => $"PC-{n % 1_000_000:D6}");
        }
        if (action == CardAction.CheckIn)
            return await c.QueryAsync<string>("SELECT serial FROM cards WHERE status = 'in_transit' AND transfer_id = @transferId ORDER BY serial LIMIT @max",
                new { transferId, max = Rules.MaxScan });
        return await c.QueryAsync<string>("SELECT serial FROM cards WHERE location_id = @locationId ORDER BY serial LIMIT 3", new { locationId });
    }

    public async Task<int> AddLocation(string? name, string? kind, int minStock)
    {
        var n = (name ?? "").Trim();
        if (n.Length is 0 or > 60) throw new Refused("Enter a name (60 characters at most).");
        if (kind is not ("office" or "ship")) throw new Refused("Kind must be office or ship.");
        if (minStock is < 0 or > 1000) throw new Refused("Minimum stock is 0 to 1000.");
        await using var c = await db.OpenConnectionAsync();
        if (await c.ExecuteScalarAsync<int>("SELECT count(*)::int FROM locations") >= 40) throw new Refused("The demo allows 40 locations.");
        try
        {
            return await c.ExecuteScalarAsync<int>("INSERT INTO locations (name, kind, min_stock) VALUES (@n, @kind, @minStock) RETURNING id", new { n, kind, minStock });
        }
        catch (PostgresException e) when (e.SqlState == PostgresErrorCodes.UniqueViolation)
        {
            throw new Refused("That name is already used.");
        }
    }

    public async Task SetMinStock(int id, int minStock)
    {
        if (minStock is < 0 or > 1000) throw new Refused("Minimum stock is 0 to 1000.");
        await using var c = await db.OpenConnectionAsync();
        if (await c.ExecuteAsync("UPDATE locations SET min_stock = @minStock WHERE id = @id", new { id, minStock }) == 0)
            throw new Refused("Unknown location.");
    }

    private static Task Log(NpgsqlConnection c, string[] list, string action, int? fromId, int? toId, int? transferId, string actor, string? note) =>
        c.ExecuteAsync("""
            INSERT INTO movements (serial, action, from_id, to_id, transfer_id, actor, note)
            SELECT unnest(@list), @action, @fromId, @toId, @transferId, @actor, @note
            """, new { list, action, fromId, toId, transferId, actor, note });
}
