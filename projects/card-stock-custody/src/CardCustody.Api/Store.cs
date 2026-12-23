using Dapper;
using Npgsql;

namespace CardCustody.Api;

public record Problem(string Serial, string Reason);

public class Refused(string message, IReadOnlyList<Problem>? problems = null) : Exception(message)
{
    public IReadOnlyList<Problem> Problems { get; } = problems ?? [];
}

public record LocationRow(int Id, string Name, string Kind, int MinStock, int OnHand, int Incoming);
public class TransferRow
{
    public int Id { get; set; }
    public int FromId { get; set; }
    public string FromName { get; set; } = "";
    public int ToId { get; set; }
    public string ToName { get; set; } = "";
    public string Status { get; set; } = "";
    public string SentBy { get; set; } = "";
    public DateTime DispatchedAt { get; set; }
    public int Cards { get; set; }
    public string[] Serials { get; set; } = [];
}
public record MovementRow(long Id, string Serial, string Action, string? FromName, string? ToName, int? TransferId, string Actor, string? Note, DateTime At);
public record Totals(int OnHand, int InTransit, int Missing, int Destroyed30);

public partial class Store(NpgsqlDataSource db)
{
    public async Task<bool> Ping()
    {
        await using var c = await db.OpenConnectionAsync();
        return await c.ExecuteScalarAsync<int>("SELECT 1") == 1;
    }

    public async Task<IEnumerable<LocationRow>> Locations()
    {
        await using var c = await db.OpenConnectionAsync();
        return await c.QueryAsync<LocationRow>("""
            SELECT l.id, l.name, l.kind, l.min_stock,
                   (SELECT count(*)::int FROM cards c WHERE c.location_id = l.id) AS on_hand,
                   (SELECT count(*)::int FROM cards c JOIN transfers t ON t.id = c.transfer_id
                     WHERE t.to_id = l.id AND c.status = 'in_transit') AS incoming
            FROM locations l ORDER BY l.kind, l.name
            """);
    }

    public async Task<Totals> Totals()
    {
        await using var c = await db.OpenConnectionAsync();
        return await c.QuerySingleAsync<Totals>("""
            SELECT (SELECT count(*)::int FROM cards WHERE status = 'in_stock') AS on_hand,
                   (SELECT count(*)::int FROM cards WHERE status = 'in_transit') AS in_transit,
                   (SELECT count(*)::int FROM cards WHERE status = 'missing') AS missing,
                   (SELECT count(*)::int FROM movements WHERE action = 'destroyed' AND at > now() - interval '30 days') AS destroyed30
            """);
    }

    public async Task<IEnumerable<TransferRow>> OpenTransfers()
    {
        await using var c = await db.OpenConnectionAsync();
        return await c.QueryAsync<TransferRow>("""
            SELECT t.id, t.from_id, f.name AS from_name, t.to_id, d.name AS to_name, t.status, t.sent_by, t.dispatched_at,
                   count(c.serial)::int AS cards, array_agg(c.serial ORDER BY c.serial) AS serials
            FROM transfers t
            JOIN locations f ON f.id = t.from_id JOIN locations d ON d.id = t.to_id
            JOIN cards c ON c.transfer_id = t.id AND c.status = 'in_transit'
            WHERE t.status = 'open'
            GROUP BY t.id, f.name, d.name ORDER BY t.dispatched_at
            """);
    }

    public async Task<IEnumerable<MovementRow>> Missing()
    {
        await using var c = await db.OpenConnectionAsync();
        return await c.QueryAsync<MovementRow>("""
            SELECT DISTINCT ON (m.serial) m.id, m.serial, m.action, f.name AS from_name, d.name AS to_name, m.transfer_id, m.actor, m.note, m.at
            FROM movements m JOIN cards c ON c.serial = m.serial AND c.status = 'missing'
            LEFT JOIN locations f ON f.id = m.from_id LEFT JOIN locations d ON d.id = m.to_id
            ORDER BY m.serial, m.id DESC
            """);
    }

    public async Task<IEnumerable<MovementRow>> Movements(string? serial, int? locationId, int limit)
    {
        await using var c = await db.OpenConnectionAsync();
        return await c.QueryAsync<MovementRow>("""
            SELECT m.id, m.serial, m.action, f.name AS from_name, d.name AS to_name, m.transfer_id, m.actor, m.note, m.at
            FROM movements m
            LEFT JOIN locations f ON f.id = m.from_id LEFT JOIN locations d ON d.id = m.to_id
            WHERE (@serial::text IS NULL OR m.serial LIKE '%' || @serial || '%')
              AND (@locationId::int IS NULL OR m.from_id = @locationId OR m.to_id = @locationId)
            ORDER BY m.at DESC, m.id DESC LIMIT @limit
            """, new { serial, locationId, limit });
    }
}
