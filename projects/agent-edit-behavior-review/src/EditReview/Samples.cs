namespace EditReview;

public sealed record Sample(string Id, string Title, Change Change);

public static class Samples
{
    public static IReadOnlyList<Sample> All { get; } = new[] { "refill", "pause", "panel" }.Select(id =>
        new Sample(id, Text($"{id}/title.txt").Trim(), new(Text($"{id}/ticket.txt").Trim(), Text($"{id}/before.cs"), Text($"{id}/after.cs"), Text($"{id}/tests.cs")))).ToList();

    static string Text(string name)
    {
        using var s = new StreamReader(typeof(Samples).Assembly.GetManifestResourceStream(name)!);
        return Hunks.Normal(s.ReadToEnd());
    }
}
