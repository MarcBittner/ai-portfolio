using System.Globalization;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace ClassBooking.Api;

public record Draft(string Focus, string Opening, IReadOnlyList<string> Questions);
public record CoachResult(Draft Draft, string Source, string? Rejected);

public static partial class Coach
{
    public static Draft Template(Review r)
    {
        if (r.Misses.Count == 0)
            return new Draft("none", $"{r.Team.Name} meets every standard.",
                ["What is working that another team should copy?", "What do you want to grow into next?"]);
        var m = r.Misses[0];
        return new Draft(m.Key, $"{m.Label} is {Num(m.Value)} {m.Unit}; the standard is {Num(m.Limit)}.",
            ["What do you think is driving this?", $"Can we try this for two sprints: {m.Action}", "What do you need from me?"]);
    }

    private static string Num(double d) => d.ToString("0.##", CultureInfo.InvariantCulture);

    [GeneratedRegex(@"\d+(\.\d+)?")]
    private static partial Regex Numbers();

    /// Returns why a draft cannot be used, or null if it agrees with the computed review.
    public static string? Check(Review r, Draft d)
    {
        var expected = r.Misses.Count == 0 ? "none" : r.Misses[0].Key;
        if (d.Focus != expected) return $"it focuses on '{d.Focus}' but the data says '{expected}' comes first";
        if (string.IsNullOrWhiteSpace(d.Opening) || d.Questions is null || d.Questions.Count is < 1 or > 5)
            return "it is missing an opening or has the wrong number of questions";
        var known = r.Misses.SelectMany(m => new[] { Num(m.Value), Num(m.Limit) }).ToHashSet();
        // "1:1" and "two sprints" style small counts are not claims about the team.
        var invented = Numbers().Matches(d.Opening + " " + string.Join(" ", d.Questions))
            .Select(x => x.Value).FirstOrDefault(n => !known.Contains(n) && n is not ("1" or "2"));
        return invented is null ? null : $"it states the number {invented}, which is not in this team's data";
    }

    public static Draft? Parse(string text)
    {
        var start = text.IndexOf('{');
        var end = text.LastIndexOf('}');
        if (start < 0 || end <= start) return null;
        try
        {
            var d = JsonSerializer.Deserialize<Draft>(text[start..(end + 1)], new JsonSerializerOptions(JsonSerializerDefaults.Web));
            return d is { Focus: not null, Opening: not null, Questions: not null } && d.Questions.All(q => q is not null) ? d : null;
        }
        catch (JsonException) { return null; }
    }

    public static async Task<CoachResult> Ask(HttpClient http, string? gateway, Review r, string visitor, CancellationToken ct)
    {
        var fallback = Template(r);
        if (string.IsNullOrEmpty(gateway)) return new CoachResult(fallback, "template (no model configured)", null);
        var focus = r.Misses.Count == 0 ? "none" : r.Misses[0].Key;
        var facts = r.Misses.Count == 0
            ? "The team meets every standard."
            : string.Join("; ", r.Misses.Take(2).Select(m => $"{m.Label} is {Num(m.Value)}, standard {Num(m.Limit)}"));
        var body = new
        {
            messages = new[]
            {
                new { role = "system", content = "You help a senior engineering manager prepare a supportive 1:1 with a team's manager. Reply with JSON only: {\"focus\":\"...\",\"opening\":\"one sentence\",\"questions\":[\"...\",\"...\"]}. Use no numbers other than those given." },
                new { role = "user", content = $"Team: {r.Team.Name}. Set focus to \"{focus}\". Facts, most urgent first: {facts}" },
            },
            max_tokens = 160,
        };
        try
        {
            using var req = new HttpRequestMessage(HttpMethod.Post, gateway.TrimEnd('/') + "/v1/chat/completions") { Content = JsonContent.Create(body) };
            req.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
            using var res = await http.SendAsync(req, ct);
            if (!res.IsSuccessStatusCode)
                return new CoachResult(fallback, $"template (model busy: HTTP {(int)res.StatusCode})", null);
            using var json = JsonDocument.Parse(await res.Content.ReadAsStringAsync(ct));
            var content = json.RootElement.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "";
            var tier = json.RootElement.TryGetProperty("x_tier", out var t) ? t.GetString() : "unknown";
            var draft = Parse(content);
            if (draft is null) return new CoachResult(fallback, "template", $"The model ({tier} tier) did not return a usable draft.");
            var why = Check(r, draft);
            return why is null
                ? new CoachResult(draft, $"model, {tier} tier, checked against the data", null)
                : new CoachResult(fallback, "template", $"The model's draft ({tier} tier) was rejected: {why}.");
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            return new CoachResult(fallback, "template (model did not answer)", null);
        }
    }
}
