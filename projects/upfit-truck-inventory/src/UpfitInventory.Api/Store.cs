namespace UpfitInventory.Api;

public interface IStore
{
    string Kind { get; }
    Task<IReadOnlyList<Truck>> Trucks();
    Task<ReserveResult> Reserve(string stock, string buyer, int expectedVersion);
    Task<FeedEntry> Apply(UpfitEvent e);
    Task<IReadOnlyList<FeedEntry>> Feed();
    Task Reset();
}

public static class FeedPolicy
{
    public static (string Outcome, string Detail) Decide(Truck? truck, UpfitEvent e)
    {
        if (truck is null) return ("Rejected", "No chassis with that stock number");
        if (e.Sequence <= truck.LastSequence)
            return ("Ignored", $"Older than update {truck.LastSequence}, which already arrived");
        if (e.Stage is not (Stages.AtUpfitter or Stages.Ready)) return ("Rejected", "Unknown stage");
        var body = Catalog.Body(e.BodyCode);
        if (body is null) return ("Rejected", "Unknown body code");
        var fit = FitRules.Check(truck.Chassis, body, 0);
        return fit.Fits ? ("Applied", $"{e.Stock} is now: {e.Stage}") : ("Rejected", string.Join(". ", fit.Problems));
    }

    public static FeedEntry Entry(UpfitEvent e, string outcome, string detail) =>
        new(e.EventId, e.Stock, e.Sequence, e.Stage, e.BodyCode, outcome, detail);

    public static FeedEntry Duplicate(UpfitEvent e) => Entry(e, "Duplicate", "Already processed; nothing changed");

    public const string Taken = "Another buyer got there first. Refresh to see the current state.";
}

public sealed class MemoryStore : IStore
{
    private const int Keep = 200;
    private readonly object gate = new();
    private Dictionary<string, Truck> trucks = Catalog.Seed().ToDictionary(t => t.Chassis.Stock);
    private readonly HashSet<string> seen = [];
    private readonly List<FeedEntry> feed = [];

    public string Kind => "memory";

    public Task<IReadOnlyList<Truck>> Trucks()
    {
        lock (gate) return Task.FromResult<IReadOnlyList<Truck>>([.. trucks.Values.OrderBy(t => t.Chassis.Stock)]);
    }

    public Task<ReserveResult> Reserve(string stock, string buyer, int expectedVersion)
    {
        lock (gate)
        {
            if (!trucks.TryGetValue(stock, out var t)) return Task.FromResult(new ReserveResult(false, "No such chassis", null));
            if (t.ReservedBy is not null || t.Version != expectedVersion)
                return Task.FromResult(new ReserveResult(false, FeedPolicy.Taken, t));
            trucks[stock] = t = t with { ReservedBy = buyer, Version = t.Version + 1 };
            return Task.FromResult(new ReserveResult(true, $"{stock} is reserved for {buyer}", t));
        }
    }

    public Task<FeedEntry> Apply(UpfitEvent e)
    {
        lock (gate)
        {
            if (seen.Count >= 10_000) seen.Clear();
            if (!seen.Add(e.EventId)) return Task.FromResult(Log(FeedPolicy.Duplicate(e)));
            var truck = trucks.GetValueOrDefault(e.Stock);
            var (outcome, detail) = FeedPolicy.Decide(truck, e);
            if (outcome == "Applied")
                trucks[e.Stock] = truck! with { Stage = e.Stage, BodyCode = e.BodyCode, LastSequence = e.Sequence, Version = truck.Version + 1 };
            return Task.FromResult(Log(FeedPolicy.Entry(e, outcome, detail)));
        }
    }

    private FeedEntry Log(FeedEntry entry)
    {
        feed.Insert(0, entry);
        if (feed.Count > Keep) feed.RemoveAt(Keep);
        return entry;
    }

    public Task<IReadOnlyList<FeedEntry>> Feed()
    {
        lock (gate) return Task.FromResult<IReadOnlyList<FeedEntry>>([.. feed]);
    }

    public Task Reset()
    {
        lock (gate)
        {
            trucks = Catalog.Seed().ToDictionary(t => t.Chassis.Stock);
            seen.Clear();
            feed.Clear();
        }
        return Task.CompletedTask;
    }
}
