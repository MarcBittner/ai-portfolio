using System.Text.Json;

namespace HandoffDesk.Api;

public sealed record Draft(string Text, string Source, string Note);

public static class Drafts
{
    static IEnumerable<string> Blocked(State s) =>
        s.Failures.Select(f => s.Students.First(x => x.Id == f.StudentId).Name);

    public static string Template(State s)
    {
        var names = Blocked(s).ToList();
        if (names.Count == 0)
            return $"Advisors: every admitted student now has class access for {Catalog.Term}. No action is needed.";
        return $"Advisors: {names.Count} admitted students cannot enter class yet: {string.Join(", ", names)}. "
            + $"{Catalog.Term} starts in {Catalog.DaysToStart} days. Engineering is working on it. "
            + "Please tell these students their admission is safe and they do not need to apply again.";
    }

    public static string? Problem(string text, State s)
    {
        var names = Blocked(s).ToList();
        if (string.IsNullOrWhiteSpace(text)) return "empty draft";
        var missing = names.Where(n => !text.Contains(n, StringComparison.OrdinalIgnoreCase)).ToList();
        if (missing.Count > 0) return "did not name " + string.Join(", ", missing);
        string[] claims = ["resolved", "fixed", "all students have access", "now have access"];
        if (names.Count > 0 && claims.FirstOrDefault(c => text.Contains(c, StringComparison.OrdinalIgnoreCase)) is { } claim)
            return $"claimed \"{claim}\" while students are still blocked";
        return null;
    }

    public static async Task<Draft> Write(State s, HttpClient http, string? gateway, string visitor)
    {
        if (string.IsNullOrWhiteSpace(gateway)) return new(Template(s), "template", "No language model is configured.");
        var facts = Template(s);
        var body = new
        {
            messages = new[]
            {
                new { role = "system", content = "You write a short, warm note to enrollment advisors in plain English, at most 90 words. Keep every student name. Add no new facts and never say the problem is solved." },
                new { role = "user", content = "Rewrite this note: " + facts },
            },
            max_tokens = 180,
        };
        try
        {
            using var req = new HttpRequestMessage(HttpMethod.Post, gateway.TrimEnd('/') + "/v1/chat/completions") { Content = JsonContent.Create(body) };
            req.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
            using var res = await http.SendAsync(req);
            if (!res.IsSuccessStatusCode) return new(facts, "template", $"The model answered {(int)res.StatusCode}.");
            using var json = JsonDocument.Parse(await res.Content.ReadAsStringAsync());
            var text = (json.RootElement.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "").Trim();
            return Problem(text, s) is { } problem
                ? new(facts, "template", $"The model draft was rejected: it {problem}.")
                : new(text, "model", "Checked: every blocked student is named and nothing is claimed as solved.");
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException or IndexOutOfRangeException)
        {
            return new(facts, "template", "The model did not answer.");
        }
    }
}
