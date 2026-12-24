using System.Text.Json;
using System.Text.RegularExpressions;

namespace BillingDesk.Api;

public sealed record Finding(string RuleId, string Text, string Backing);
public sealed record Review(string Source, string Note, IReadOnlyList<Finding> Findings);

public static partial class Reviewer
{
    [GeneratedRegex(@"^[ \t\-*#]*(?<id>[A-Z]{2,4}-\d{2})\**[ \t]*[:\-|][ \t]*\**(?<verdict>BROKEN|OK)\b\**(?<rest>.*(?:\n(?![ \t\-*#]*[A-Z]{2,4}-\d{2}).+)*)", RegexOptions.Multiline)]
    private static partial Regex Line();

    [GeneratedRegex(@"\bnot (being )?(violated|broken)\b", RegexOptions.IgnoreCase)]
    private static partial Regex Retracted();

    public static Review Judge(string answer, IReadOnlyList<KnowledgeFile> files, Run run, string source)
    {
        var known = files.SelectMany(f => f.Rules).Select(r => r.Id).ToHashSet();
        var findings = new List<Finding>();
        var dropped = 0;
        var retracted = 0;
        var lines = Line().Matches(answer);
        foreach (var match in lines.Where(m => m.Groups["verdict"].Value == "BROKEN"))
        {
            var id = match.Groups["id"].Value;
            if (!known.Contains(id)) { dropped++; continue; }
            if (findings.Any(f => f.RuleId == id)) continue;
            if (Retracted().IsMatch(match.Value)) { retracted++; continue; }
            var checks = run.Checks.Where(c => c.RuleId == id).ToList();
            var backing = checks.Count == 0 ? "No check covers this rule. Read the code yourself."
                : checks.Any(c => !c.Passed) ? "Confirmed: a check for this rule fails."
                : "Not confirmed: the checks for this rule pass.";
            var reason = string.Join(' ', match.Groups["rest"].Value.Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
                .TrimStart('-', ':', '.', ' ').Replace("Reason: ", "");
            var quoted = files.SelectMany(f => f.Rules).First(r => r.Id == id).Text;
            if (reason.StartsWith(quoted, StringComparison.Ordinal)) reason = reason[quoted.Length..].TrimStart('-', ':', '.', ' ');
            findings.Add(new(id, reason.Length > 260 ? reason[..260] + "..." : reason, backing));
        }
        var note = lines.Count == 0 ? "The model did not answer in the form asked for, so nothing was taken from it."
            : findings.Count == 0 ? "The model named no broken rule. That is not proof the change is safe."
            : "Each finding is compared with the checks.";
        if (dropped > 0) note += $" {dropped} finding(s) cited a rule the model was never given and were removed.";
        if (retracted > 0) note += $" {retracted} finding(s) said the rule is not violated and were removed.";
        foreach (var id in run.Checks.Where(c => !c.Passed).Select(c => c.RuleId).Distinct().Where(id => findings.All(f => f.RuleId != id)))
            note += $" The checks {(findings.Count > 0 ? "also " : "")}fail {id}. The reviewer {(known.Contains(id) ? "did not report it" : "was not given that rule")}.";
        return new(source, note, findings);
    }

    public static async Task<Review> Ask(WorkItem item, IReadOnlyList<KnowledgeFile> files, Run run, HttpClient http, string? gateway, string visitor)
    {
        static Review Unavailable(string why) => new("none", why + " Rely on the checks.", []);
        if (files.Count == 0) return Unavailable("No knowledge file is attached, so the reviewer has no rules to check against.");
        if (string.IsNullOrWhiteSpace(gateway)) return Unavailable("No language model is configured.");
        var rules = string.Join('\n', files.SelectMany(f => f.Rules).Select(r => $"{r.Id}: {r.Text}"));
        var body = new
        {
            messages = new[]
            {
                new { role = "system", content = "You are a strict C# code reviewer. Compare the code with each team rule. Only use rule IDs from the list." },
                new { role = "user", content = $"Team rules:\n{rules}\n\nRequest: {item.Request}\n\nNew code:\n{Work.Source(item, "draft")}\nGo through the rules one by one. For each write one line: the rule ID, then BROKEN or OK, then a short reason about this code." },
            },
            max_tokens = 380,
            temperature = 0,
        };
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, gateway.TrimEnd('/') + "/v1/chat/completions") { Content = JsonContent.Create(body) };
            request.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
            using var response = await http.SendAsync(request);
            if (!response.IsSuccessStatusCode) return Unavailable($"The model answered {(int)response.StatusCode}.");
            using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
            var answer = json.RootElement.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "";
            var model = json.RootElement.TryGetProperty("model", out var name) ? name.GetString() : null;
            var small = json.RootElement.TryGetProperty("x_tier", out var tier) && tier.GetString() == "fallback";
            return Judge(answer, files, run, (model ?? "a language model") + (small ? " (small fallback model, often wrong)" : ""));
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException or IndexOutOfRangeException)
        {
            return Unavailable("The model did not answer.");
        }
    }
}
