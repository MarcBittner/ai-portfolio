using System.Collections.Concurrent;

namespace UpfitInventory.Api;

public record Match(string Stock, string Model, string Dealer, string City, string BodyCode, string Body, string Upfitter,
    string Availability, int PayloadLb, int Price, int Version);

public record Miss(string Stock, string Model, string Reason);

public record SearchResult(IReadOnlyList<Match> Matches, IReadOnlyList<Miss> Misses, bool Cached);

public sealed class Search(IStore store)
{
    private readonly ConcurrentDictionary<(long, string, int), SearchResult> cache = new();
    private long generation;

    // A write moves the generation on, so a result computed before it can never be served after it.
    public void Invalidate()
    {
        Interlocked.Increment(ref generation);
        cache.Clear();
    }

    public async Task<SearchResult> Find(string bodyType, int minPayloadLb)
    {
        var key = (Interlocked.Read(ref generation), bodyType, minPayloadLb);
        if (cache.TryGetValue(key, out var hit)) return hit with { Cached = true };
        var result = Match(await store.Trucks(), bodyType, minPayloadLb);
        if (cache.Count < 500) cache[key] = result;
        return result;
    }

    public static SearchResult Match(IReadOnlyList<Truck> trucks, string bodyType, int minPayloadLb)
    {
        var matches = new List<Match>();
        var misses = new List<Miss>();
        foreach (var t in trucks)
        {
            var c = t.Chassis;
            if (t.ReservedBy is not null)
            {
                misses.Add(new(c.Stock, c.Model, $"Reserved by {t.ReservedBy}"));
                continue;
            }
            var installed = Catalog.Body(t.BodyCode);
            if (installed is not null && installed.Type != bodyType)
            {
                misses.Add(new(c.Stock, c.Model, $"Already has a {installed.Name}"));
                continue;
            }
            var choices = installed is not null ? [installed] : Catalog.Bodies.Where(b => b.Type == bodyType).ToArray();
            var fits = choices.Select(b => (Body: b, Fit: FitRules.Check(c, b, minPayloadLb))).ToList();
            var best = fits.Where(x => x.Fit.Fits).OrderBy(x => x.Body.Price).FirstOrDefault();
            if (best.Body is null)
            {
                var closest = fits.OrderBy(x => x.Fit.Problems.Count).First();
                misses.Add(new(c.Stock, c.Model, string.Join(". ", closest.Fit.Problems)));
                continue;
            }
            var availability = t.Stage switch
            {
                Stages.Ready => "Ready now",
                Stages.AtUpfitter => "At upfitter",
                _ => $"Build in {best.Body.LeadWeeks} weeks",
            };
            matches.Add(new(c.Stock, c.Model, c.Dealer, c.City, best.Body.Code, best.Body.Name, best.Body.Upfitter,
                availability, best.Fit.PayloadLb, c.Price + best.Body.Price, t.Version));
        }
        var ordered = matches.OrderBy(m => m.Availability == "Ready now" ? 0 : m.Availability == "At upfitter" ? 1 : 2)
            .ThenBy(m => m.Price).ToList();
        return new SearchResult(ordered, misses, false);
    }
}
