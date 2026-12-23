namespace WeatherGateway;

public record Change(string Level, string What, List<string> Affected);
public record ReleaseReport(bool CanPublish, List<string> Errors, List<Change> Changes);

public static class ReleaseCheck
{
    public static ReleaseReport Compare(GatewayConfig live, GatewayConfig next)
    {
        var errors = next.Validate();
        if (errors.Count > 0) return new(false, errors, []);
        var changes = new List<Change>();
        var active = live.Subscriptions.Where(s => s.Active).ToList();
        List<string> OnProduct(string name) => active.Where(s => s.Product == name).Select(s => s.Customer).ToList();
        List<string> OnVersion(string version) => active
            .Where(s => live.Products.Any(p => p.Name == s.Product && p.Versions.Contains(version)))
            .Select(s => s.Customer).ToList();
        void Breaking(string what, List<string> who) => changes.Add(new("breaking", what, who));
        void Safe(string what) => changes.Add(new("safe", what, []));

        if (live.RequireKey && !next.RequireKey) Breaking("Subscription key no longer required: the API would be open to anyone", []);
        if (!live.RequireKey && next.RequireKey) Breaking("Subscription key now required", []);

        foreach (var old in live.Apis)
        {
            var now = next.Apis.FirstOrDefault(a => a.Version == old.Version);
            if (now is null) { Breaking($"Version {old.Version} removed", OnVersion(old.Version)); continue; }
            foreach (var op in old.Operations.Except(now.Operations)) Breaking($"{old.Version} {op} removed", OnVersion(old.Version));
            foreach (var op in now.Operations.Except(old.Operations)) Safe($"{old.Version} {op} added");
            if (old.Deprecated != now.Deprecated) Safe($"{old.Version} {(now.Deprecated ? $"marked deprecated, sunset {now.Sunset}" : "no longer deprecated")}");
            else if (now.Deprecated && string.CompareOrdinal(now.Sunset, old.Sunset) < 0) Breaking($"{old.Version} sunset moved earlier to {now.Sunset}", OnVersion(old.Version));
            else if (old.Sunset != now.Sunset) Safe($"{old.Version} sunset moved to {now.Sunset}");
        }
        foreach (var added in next.Apis.Where(a => live.Apis.All(o => o.Version != a.Version))) Safe($"Version {added.Version} added");

        foreach (var old in live.Products)
        {
            var now = next.Products.FirstOrDefault(p => p.Name == old.Name);
            if (now is null) { Breaking($"Product {old.Name} removed", OnProduct(old.Name)); continue; }
            foreach (var v in old.Versions.Except(now.Versions)) Breaking($"{old.Name} loses version {v}", OnProduct(old.Name));
            foreach (var op in old.Operations.Except(now.Operations)) Breaking($"{old.Name} loses {op}", OnProduct(old.Name));
            foreach (var v in now.Versions.Except(old.Versions)) Safe($"{old.Name} gains version {v}");
            foreach (var op in now.Operations.Except(old.Operations)) Safe($"{old.Name} gains {op}");
            if (now.RequestsPerMinute < old.RequestsPerMinute)
                Breaking($"{old.Name} limit lowered from {old.RequestsPerMinute} to {now.RequestsPerMinute} a minute", OnProduct(old.Name));
            else if (now.RequestsPerMinute > old.RequestsPerMinute)
                Safe($"{old.Name} limit raised from {old.RequestsPerMinute} to {now.RequestsPerMinute} a minute");
        }
        foreach (var added in next.Products.Where(p => live.Products.All(o => o.Name != p.Name))) Safe($"Product {added.Name} added");

        foreach (var old in live.Subscriptions)
        {
            var now = next.Subscriptions.FirstOrDefault(s => s.Key == old.Key);
            if (old.Active && (now is null || !now.Active)) Breaking($"Key for {old.Customer} stops working", [old.Customer]);
            else if (now is not null && now.Product != old.Product) Breaking($"{old.Customer} moves from {old.Product} to {now.Product}", [old.Customer]);
            else if (now is not null && !old.Active && now.Active) Safe($"{old.Customer} reactivated");
        }
        foreach (var added in next.Subscriptions.Where(s => live.Subscriptions.All(o => o.Key != s.Key))) Safe($"Subscription added for {added.Customer}");

        return new(changes.All(c => c.Level != "breaking"), errors, changes);
    }
}
