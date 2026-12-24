using System.Net;
using System.Text.Json;
using Dapper;
using Npgsql;
using OfferDesk.Domain;

namespace OfferDesk;

public sealed record SiteWrite(string Stock, long Version, OfferSheet? Sheet);
public sealed record SiteOffer(string Stock, long Version, OfferSheet? Sheet, int Writes);

/// <summary>Stands in for the dealers' website platforms. It owns its table and is only reached over HTTP.</summary>
public static class DealerSites
{
    public static readonly string[] Modes = ["normal", "halfway", "down"];

    public static void Map(WebApplication app)
    {
        app.MapGet("/sites/{desk}/{dealer}/offers", async (string desk, string dealer, NpgsqlDataSource db) =>
        {
            await using var c = await db.OpenConnectionAsync();
            var mode = await Mode(c, desk, dealer);
            if (mode is null) return Results.NotFound();
            if (mode == "down") return Results.StatusCode(503);
            var rows = await c.QueryAsync<(string Stock, long Version, string? Sheet, int Writes)>(
                "SELECT stock, version, sheet, writes FROM site_offer WHERE desk = @desk AND dealer = @dealer ORDER BY stock", new { desk, dealer });
            return Results.Ok(rows.Select(r => new SiteOffer(r.Stock, r.Version, Sheets.Read(r.Sheet), r.Writes)));
        });

        app.MapPut("/sites/{desk}/{dealer}/offers", async (string desk, string dealer, SiteWrite[] offers, NpgsqlDataSource db, CancellationToken gone) =>
        {
            if (offers.Any(o => o?.Stock is null)) return Results.BadRequest();
            await using var c = await db.OpenConnectionAsync();
            var mode = await Mode(c, desk, dealer);
            if (mode is null) return Results.NotFound();
            if (mode == "down") return Results.StatusCode(503);
            var hang = mode == "halfway";
            foreach (var o in hang ? offers.Take((offers.Length + 1) / 2) : offers)
                // An older version never replaces a newer one, and the same version changes nothing.
                await c.ExecuteAsync("""
                    INSERT INTO site_offer (desk, dealer, stock, version, sheet) VALUES (@desk, @dealer, @Stock, @Version, @sheet)
                    ON CONFLICT (desk, dealer, stock) DO UPDATE SET version = excluded.version, sheet = excluded.sheet, writes = site_offer.writes + 1
                    WHERE site_offer.version < excluded.version
                    """, new { desk, dealer, o.Stock, o.Version, sheet = Sheets.Write(o.Sheet) });
            if (hang)
            {
                await c.ExecuteAsync("UPDATE dealer SET mode = 'normal' WHERE desk = @desk AND id = @dealer", new { desk, dealer });
                await c.CloseAsync();
                await Task.Delay(TimeSpan.FromSeconds(10), gone);
            }
            var held = await c.QueryAsync<(string Stock, long Version)>(
                "SELECT stock, version FROM site_offer WHERE desk = @desk AND dealer = @dealer AND stock = ANY(@stocks)",
                new { desk, dealer, stocks = offers.Select(o => o.Stock).ToArray() });
            return Results.Ok(held.ToDictionary(h => h.Stock, h => h.Version));
        });
    }

    static Task<string?> Mode(NpgsqlConnection c, string desk, string dealer) =>
        c.QuerySingleOrDefaultAsync<string>("SELECT mode FROM dealer WHERE desk = @desk AND id = @dealer", new { desk, dealer });
}

public static class Sheets
{
    static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    public static OfferSheet? Read(string? text) => text is null ? null : JsonSerializer.Deserialize<OfferSheet>(text, Json);
    public static string? Write(OfferSheet? sheet) => sheet is null ? null : JsonSerializer.Serialize(sheet, Json);
}

public enum SendResult { Answered, Refused, NoAnswer }

public sealed class SiteClient(HttpClient http)
{
    /// <summary>Refused means nothing was written. No answer means some of it may have been.</summary>
    public async Task<(SendResult Result, IReadOnlyDictionary<string, long> Held)> Send(string desk, string dealer, IEnumerable<SiteWrite> offers)
    {
        try
        {
            using var r = await http.PutAsJsonAsync($"sites/{desk}/{dealer}/offers", offers);
            if (r.StatusCode is HttpStatusCode.ServiceUnavailable or HttpStatusCode.NotFound) return (SendResult.Refused, new Dictionary<string, long>());
            r.EnsureSuccessStatusCode();
            return (SendResult.Answered, (await r.Content.ReadFromJsonAsync<Dictionary<string, long>>())!);
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException)
        {
            return (SendResult.NoAnswer, new Dictionary<string, long>());
        }
    }

    public async Task<IReadOnlyList<SiteOffer>?> Read(string desk, string dealer)
    {
        try { return await http.GetFromJsonAsync<List<SiteOffer>>($"sites/{desk}/{dealer}/offers"); }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException) { return null; }
    }
}
