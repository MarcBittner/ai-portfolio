using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace RequestDesk.Api.Domain;

public sealed record Draft(string Text, string Source);

public interface IModel
{
    Task<(string Text, string Label)?> Complete(string system, string prompt);
}

public sealed class Gateway(HttpClient http, IConfiguration config) : IModel
{
    public async Task<(string, string)?> Complete(string system, string prompt)
    {
        var url = config["LLM_GATEWAY_URL"];
        if (string.IsNullOrEmpty(url)) return null;
        try
        {
            using var res = await http.PostAsJsonAsync($"{url.TrimEnd('/')}/v1/chat/completions", new
            {
                messages = new[] { new { role = "system", content = system }, new { role = "user", content = prompt } },
                max_tokens = 250,
            });
            res.EnsureSuccessStatusCode();
            var body = await res.Content.ReadFromJsonAsync<JsonElement>();
            if (body.TryGetProperty("x_tier", out var tier) && tier.GetString() == "offline") return null;
            var text = body.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString();
            var label = body.TryGetProperty("x_label", out var l) ? l.GetString() : null;
            return string.IsNullOrWhiteSpace(text) ? null : (text.Trim(), label ?? "language model");
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            return null;
        }
    }
}

public static partial class Letters
{
    public const string Name = "[NAME]";

    public static string Template(ServiceRequest r) => r.Status == "approved"
        ? $"Dear {Name},\n\nYour care team approved your request for {r.Service.ToLowerInvariant()}. Your care coordinator will call you to arrange it.\n\nYour care team"
        : $"Dear {Name},\n\nYour care team did not approve your request for {r.Service.ToLowerInvariant()}. The reason: {r.DenialReason!.TrimEnd('.')}.\n\nYou have the right to appeal this decision. Your care coordinator can help you file an appeal.\n\nYour care team";

    public static List<string> Problems(string text, ServiceRequest r)
    {
        var problems = new List<string>();
        if (!text.Contains(Name)) problems.Add("does not address the participant");
        if (!text.Contains(r.Service, StringComparison.OrdinalIgnoreCase)) problems.Add("does not name the service");
        if (r.Status == "denied")
        {
            if (!text.Contains("appeal", StringComparison.OrdinalIgnoreCase)) problems.Add("does not mention the right to appeal");
            if (!NotApproved().IsMatch(text)) problems.Add("does not say the request was not approved");
        }
        else if (NotApproved().IsMatch(text) || !text.Contains("approved", StringComparison.OrdinalIgnoreCase))
            problems.Add("does not say the request was approved");
        if (DiagnosisCode().IsMatch(text)) problems.Add("contains a diagnosis code");
        if (Contact().IsMatch(text)) problems.Add("contains a phone number or link nobody supplied");
        if (Placeholder().IsMatch(text.Replace(Name, ""))) problems.Add("leaves a blank to fill in");
        return problems;
    }

    // The model is never given the participant's name; it writes [NAME] and the server fills it in.
    public static async Task<Draft> Write(ServiceRequest r, IModel model)
    {
        var facts = $"Service: {r.Service}\nDecision: {(r.Status == "approved" ? "approved" : "not approved")}" +
                    (r.DenialReason is null ? "" : $"\nReason: {r.DenialReason}\nThey may appeal and their care coordinator can help.");
        var reply = await model.Complete(
            $"Write a short, warm letter at a 6th grade reading level from a care team to an older adult. Start with 'Dear {Name},' exactly. " +
            "Include the exact words given as Service, unchanged. Give the reason as given. Use the words 'approved' or 'not approved'. No phone numbers, dates, codes or other blanks. Sign it 'Your care team'.",
            facts);
        string source;
        if (reply is null) source = "Standard template (no model available)";
        else if (Problems(reply.Value.Text, r) is { Count: > 0 } p) source = $"Standard template (model draft rejected: {string.Join("; ", p)})";
        else return new(Fill(reply.Value.Text, r), $"Drafted by {reply.Value.Label}, passed every check");
        return new(Fill(Template(r), r), source);
    }

    private static string Fill(string text, ServiceRequest r) => text.Replace(Name, r.Participant.Split(' ')[0]);

    [GeneratedRegex(@"\b(not (been )?approved|denied|(cannot|can't|could not|unable to) approve|did not approve)\b", RegexOptions.IgnoreCase)]
    private static partial Regex NotApproved();
    [GeneratedRegex(@"\b[A-TV-Z]\d{2}\.\d{1,4}\b")]
    private static partial Regex DiagnosisCode();
    [GeneratedRegex(@"(\d{3}[-. ]\d{4}|https?://|www\.)")]
    private static partial Regex Contact();
    [GeneratedRegex(@"\[[^\]]*\]|_{3,}")]
    private static partial Regex Placeholder();
}
