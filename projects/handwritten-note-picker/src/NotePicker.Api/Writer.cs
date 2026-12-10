using System.Net.Http.Json;
using System.Text.Json;

namespace NotePicker.Api;

public record Draft(string Text, string Source, string? Rejected, IReadOnlyList<Problem> RejectedFor);

public sealed class Writer(HttpClient http, IConfiguration config, ILogger<Writer> log)
{
    private const string System =
        "You write the opening sentence of a handwritten note to a business customer. You are given a private remark about them. " +
        "Reply with one warm sentence, under 25 words, that wishes them well on that subject and speaks to them as 'you'. " +
        "Do not ask a question, do not start with 'I', and do not quote the remark.\n" +
        "Remark: Opening a second shop in May.\nSentence: Wishing you a smooth and busy opening for the new shop this May.\n" +
        "Remark: Waiting on their accountant before deciding.\nSentence: Hope the planning with your accountant is going smoothly and the year is wrapping up well.";

    private const int MaxOpeningWords = 35;

    public async Task<Draft> Write(Account a, string visitor, CancellationToken ct)
    {
        var gateway = config["LLM_GATEWAY_URL"]?.TrimEnd('/');
        if (string.IsNullOrEmpty(gateway)) return Offline(a, "template (no model configured)");
        var prompt = $"Remark: {a.Fact}\nSentence:";
        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, $"{gateway}/v1/chat/completions")
            {
                Content = JsonContent.Create(new
                {
                    messages = new[] { new { role = "system", content = System }, new { role = "user", content = prompt } },
                    max_tokens = 60,
                }),
            };
            request.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
            using var response = await http.SendAsync(request, ct);
            if (!response.IsSuccessStatusCode) return Offline(a, "template (model busy or over its limit)");
            using var json = JsonDocument.Parse(await response.Content.ReadAsStringAsync(ct));
            var root = json.RootElement;
            var tier = root.TryGetProperty("x_tier", out var t) ? t.GetString() : null;
            if (tier == "offline") return Offline(a, "template (no model answered)");
            var label = root.TryGetProperty("x_label", out var l) ? l.GetString() : null;
            var opening = root.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString()?.Trim().Split('\n')[0].Trim().Trim('"') ?? "";
            var text = Letter.Compose(a, opening);
            var problems = Letter.Check(a, text).ToList();
            var words = opening.Split(' ', StringSplitOptions.RemoveEmptyEntries).Length;
            if (words is 0 or > MaxOpeningWords) problems.Add(new("One short opening line", $"{words} words."));
            var source = string.IsNullOrEmpty(label) ? tier == "fallback" ? "small fallback model" : "free hosted model" : label;
            return problems.Count == 0
                ? new Draft(text, $"{source}; it wrote the first sentence", null, [])
                : new Draft(Letter.Template(a), "template (the model's line failed the checks)", opening, problems);
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException or InvalidOperationException or IndexOutOfRangeException)
        {
            if (ct.IsCancellationRequested) throw;
            log.LogWarning("model call failed: {Message}", e.Message);
            return Offline(a, "template (no model answered)");
        }
    }

    private static Draft Offline(Account a, string source) => new(Letter.Template(a), source, null, []);
}
