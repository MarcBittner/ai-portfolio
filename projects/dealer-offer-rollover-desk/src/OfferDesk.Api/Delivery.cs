using System.Threading.Channels;
using Dapper;
using Npgsql;
using OfferDesk.Domain;

namespace OfferDesk;

public sealed class DeliveryQueue
{
    readonly Channel<(string Desk, string Dealer)> _channel = Channel.CreateUnbounded<(string, string)>();
    public void Wake(string desk, string dealer) => _channel.Writer.TryWrite((desk, dealer));
    public IAsyncEnumerable<(string Desk, string Dealer)> Read(CancellationToken stop) => _channel.Reader.ReadAllAsync(stop);
}

/// <summary>Sends queued offers to the dealer sites. The queue is the job table; the channel only says where to look.</summary>
public sealed class DeliveryWorker(NpgsqlDataSource db, DeliveryQueue queue, SiteClient sites, ILogger<DeliveryWorker> log) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stop)
    {
        await Recover();
        await Parallel.ForEachAsync(queue.Read(stop), new ParallelOptions { MaxDegreeOfParallelism = 4, CancellationToken = stop }, async (work, _) =>
        {
            try { await Deliver(work.Desk, work.Dealer); }
            catch (Exception e)
            {
                log.LogError(e, "Delivery failed");
                try { await Unsettle(work.Desk, work.Dealer); } catch (Exception again) { log.LogError(again, "The delivery stays open until a restart"); }
            }
        });
    }

    /// <summary>After a crash a job marked "sending" may or may not have arrived, so it needs a read back, not a second send.</summary>
    async Task Recover()
    {
        await using var c = await db.OpenConnectionAsync();
        await c.ExecuteAsync("UPDATE job SET state = 'unconfirmed' WHERE state = 'sending'");
        foreach (var (desk, dealer) in await c.QueryAsync<(string, string)>("SELECT DISTINCT desk, dealer FROM job WHERE state = 'queued'"))
            queue.Wake(desk, dealer);
    }

    /// <summary>A delivery that broke off on this side may have arrived, so it waits for a read back like one without an answer.</summary>
    async Task Unsettle(string desk, string dealer)
    {
        await using var c = await db.OpenConnectionAsync();
        await c.ExecuteAsync("UPDATE job SET state = 'unconfirmed' WHERE desk = @desk AND dealer = @dealer AND state = 'sending'", new { desk, dealer });
    }

    async Task Deliver(string desk, string dealer)
    {
        await using var c = await db.OpenConnectionAsync();
        var jobs = (await c.QueryAsync<(long Id, string Stock, long Version, string? Sheet)>("""
            UPDATE job SET state = 'sending' WHERE id IN (
              SELECT id FROM job WHERE desk = @desk AND dealer = @dealer AND state = 'queued' ORDER BY stock FOR UPDATE SKIP LOCKED)
            RETURNING id, stock, version, sheet
            """, new { desk, dealer })).OrderBy(j => j.Stock, StringComparer.Ordinal).ToList();
        if (jobs.Count == 0) return;
        await c.CloseAsync();

        var (result, held) = await sites.Send(desk, dealer, jobs.Select(j => new SiteWrite(j.Stock, j.Version, Sheets.Read(j.Sheet))));

        await c.OpenAsync();
        await using var tx = await c.BeginTransactionAsync();
        if (await c.ExecuteScalarAsync<string>("SELECT id FROM desk WHERE id = @desk FOR UPDATE", new { desk }, tx) is null) return;
        var (confirmed, settled) = (0, 0);
        foreach (var j in jobs)
        {
            var landed = result == SendResult.Answered && held.TryGetValue(j.Stock, out var version) && version == j.Version;
            var state = landed ? "confirmed" : result == SendResult.Refused ? "refused" : "unconfirmed";
            var still = await c.ExecuteAsync("UPDATE job SET state = @state WHERE id = @Id AND state = 'sending'", new { state, j.Id }, tx);
            settled += still;
            if (!landed || still == 0) continue;
            await Known.Set(c, tx, desk, dealer, j.Stock, Sheets.Read(j.Sheet));
            confirmed++;
        }
        // A reset in the meantime deleted these jobs, and the fresh desk must not report them.
        if (settled == 0) return;
        var text = result switch
        {
            SendResult.Refused => $"Site is down. {jobs.Count} offers refused, nothing written.",
            SendResult.NoAnswer => $"Stopped answering after {jobs.Count} offers were sent. Some may be live.",
            _ when confirmed == jobs.Count => $"{confirmed} offers confirmed.",
            _ => $"{confirmed} of {jobs.Count} offers confirmed.",
        };
        var name = await c.QuerySingleOrDefaultAsync<string>("UPDATE dealer SET last_result = @text WHERE desk = @desk AND id = @dealer RETURNING name", new { desk, dealer, text }, tx);
        if (name is not null) await c.ExecuteAsync("INSERT INTO event (desk, text) VALUES (@desk, @text)", new { desk, text = $"{name}: {text}" }, tx);
        await tx.CommitAsync();
    }
}

public static class Known
{
    /// <summary>The last real numbers stay when an offer is taken down, so the next number is still checked against them.</summary>
    public static Task Set(NpgsqlConnection c, NpgsqlTransaction tx, string desk, string dealer, string stock, OfferSheet? sheet) => c.ExecuteAsync("""
        INSERT INTO known_offer (desk, dealer, stock, sheet, last_price, last_finance, last_lease)
        VALUES (@desk, @dealer, @stock, @text, @Price, @Finance, @Lease)
        ON CONFLICT (desk, dealer, stock) DO UPDATE SET sheet = excluded.sheet,
          last_price = coalesce(excluded.last_price, known_offer.last_price),
          last_finance = coalesce(excluded.last_finance, known_offer.last_finance),
          last_lease = coalesce(excluded.last_lease, known_offer.last_lease)
        """, new { desk, dealer, stock, text = Sheets.Write(sheet), sheet?.Price, sheet?.Finance, sheet?.Lease }, tx);
}
