using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace SquadDesk.Api;

public record Draft(string Source, string Text, string? Rejected);

public static partial class Update
{
    public const string System =
        "You write a short sprint update from a software squad to Product. Plain words, at most 90 words. "
        + "Use only the facts given. Name every at-risk story by its id. Never say the sprint is on track when stories are at risk.";

    [GeneratedRegex(@"LV-\d+")]
    private static partial Regex Ids();

    [GeneratedRegex(@"(\d+)\s+(?:open\s+)?stor(?:y|ies)", RegexOptions.IgnoreCase)]
    private static partial Regex StoryCounts();

    public static string Facts(Board b)
    {
        var risk = b.Stories.Where(l => l.AtRisk).Select(l => $"{l.Story.Id} {l.Story.Title} ({l.Story.Blocker ?? l.Why})");
        return $"Sprint {b.Sprint}, day {b.Day} of {b.Length}. {b.PointsDone} points done, {b.PointsOpen} points open, {b.PointsAtRisk} points at risk.\n"
            + "At risk:\n" + string.Join("\n", risk);
    }

    public static string Template(Board b)
    {
        var risk = b.Stories.Where(l => l.AtRisk).ToList();
        var head = $"Sprint {b.Sprint}, day {b.Day} of {b.Length}: {b.PointsDone} points done, {b.PointsOpen} open.";
        return risk.Count == 0
            ? $"{head} Nothing is at risk."
            : $"{head} {b.PointsAtRisk} points are at risk: "
                + string.Join("; ", risk.Select(l => $"{l.Story.Id} ({l.Story.Blocker ?? l.Why})")) + ".";
    }

    /// Returns why a model draft cannot be shown, or null when it can.
    public static string? Check(string text, Board b)
    {
        var named = Ids().Matches(text).Select(m => m.Value).ToHashSet();
        var known = b.Stories.Select(l => l.Story.Id).ToHashSet();
        var unknown = named.Except(known).ToList();
        if (unknown.Count > 0) return $"it names {string.Join(", ", unknown)}, not in this sprint";
        var missing = b.Stories.Where(l => l.AtRisk && !named.Contains(l.Story.Id)).Select(l => l.Story.Id).ToList();
        if (missing.Count > 0) return $"it leaves out {string.Join(", ", missing)}";
        int[] counts = [b.Stories.Length, b.Blocked, b.Stories.Count(l => l.AtRisk)];
        var wrong = StoryCounts().Matches(text).FirstOrDefault(m => !counts.Contains(int.Parse(m.Groups[1].Value)));
        if (wrong is not null) return $"it says \"{wrong.Value}\", which the board does not show";
        if (b.PointsAtRisk > 0 && text.Contains("on track", StringComparison.OrdinalIgnoreCase)) return "it says on track while work is at risk";
        return string.IsNullOrWhiteSpace(text) ? "it is empty" : null;
    }

    public static async Task<Draft> Write(Board b, HttpClient http, string? gateway, string visitor, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(gateway)) return new("template", Template(b), "no model is configured");
        try
        {
            var body = new { messages = new[] { new { role = "system", content = System }, new { role = "user", content = Facts(b) } }, max_tokens = 250 };
            using var req = new HttpRequestMessage(HttpMethod.Post, gateway.TrimEnd('/') + "/v1/chat/completions") { Content = JsonContent.Create(body) };
            req.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
            using var res = await http.SendAsync(req, ct);
            res.EnsureSuccessStatusCode();
            using var json = JsonDocument.Parse(await res.Content.ReadAsStringAsync(ct));
            var text = json.RootElement.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString()?.Trim() ?? "";
            var why = Check(text, b);
            return why is null ? new("model", text, null) : new("template", Template(b), why);
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            return new("template", Template(b), "the model did not answer");
        }
    }
}
