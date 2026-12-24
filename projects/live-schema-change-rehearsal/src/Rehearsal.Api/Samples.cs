namespace Rehearsal.Api;

public record Sample(string Id, string Label, Release Release, Dictionary<string, long> Rows);

public static class Samples
{
    public static readonly IReadOnlyList<Sample> All =
    [
        Make("owner-rename", "4.7: rename a column, add an index and a foreign key", "4.6", "4.7", "owner-rename", "old-owner", "new-owner"),
        Make("channel-required", "4.8: make contact channel required", "4.7", "4.8", "channel-required", "old-channel", "new-channel"),
        Make("owner-copy", "4.7 second try: copy the column in batches", "4.6", "4.7", "owner-copy", "old-owner", "new-owner"),
        Make("closed-date", "4.9: add a closed date, already done carefully", "4.8", "4.9", "closed-date", "old-plain", "new-plain"),
    ];

    static Sample Make(string id, string label, string old, string @new, string migration, string oldQueries, string newQueries) => new(
        id, label, new(label, old, @new, Text("tables"), Text(oldQueries), Text(newQueries), Text(migration)),
        new() { ["service_requests"] = 4_200_000, ["sites"] = 1_800 });

    static string Text(string name)
    {
        using var stream = typeof(Samples).Assembly.GetManifestResourceStream(name) ?? throw new InvalidOperationException($"Sample {name} is missing.");
        return new StreamReader(stream).ReadToEnd().Trim() + "\n";
    }
}
