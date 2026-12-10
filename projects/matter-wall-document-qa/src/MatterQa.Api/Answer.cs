using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace MatterQa;

public record Citation(string DocId, string MatterId, string Title, int Page, string Quote);
public record Draft(string Text, List<Citation> Citations, string AnsweredBy, string? Note);

public static partial class Quoting
{
    public static string[] Sentences(string page) =>
        SentenceEnd().Split(page).Select(s => s.Trim()).Where(s => s.Length > 12).ToArray();

    [GeneratedRegex(@"(?<=[.!?])\s+")]
    private static partial Regex SentenceEnd();

    /// <summary>The quoting answerer: no model, copies the best sentence of the best page.</summary>
    public static Draft Extract(string question, IReadOnlyList<Passage> passages, string? note = null)
    {
        var q = Search.Terms(question);
        var best = passages.SelectMany(p => Sentences(p.Text).Select(s => (p, s, hits: Search.Terms(s).Count(q.Contains))))
            .OrderByDescending(x => x.hits).ThenByDescending(x => x.p.Score).First();
        var c = new Citation(best.p.DocId, best.p.MatterId, best.p.Title, best.p.Page, best.s);
        return new(best.s, [c], "built-in quoting answerer (no model)", note);
    }

    [GeneratedRegex(@"\d+(?:[.,]\d+)*")]
    private static partial Regex Number();

    /// <summary>A model answer is released only if its quote is word for word on a retrieved page and it invents no number.</summary>
    public static (Citation? Citation, string? Problem) Check(string answer, int source, string quote, IReadOnlyList<Passage> passages)
    {
        if (source < 1 || source > passages.Count) return (null, "cited a source that was not retrieved");
        var p = passages[source - 1];
        if (quote.Trim().Length < 12 || !p.Text.Contains(quote.Trim(), StringComparison.OrdinalIgnoreCase))
            return (null, "quote is not on the cited page");
        var known = Number().Matches(string.Join(" ", passages.Select(x => x.Text))).Select(m => m.Value).ToHashSet();
        var invented = Number().Matches(answer).Select(m => m.Value).FirstOrDefault(n => !known.Contains(n));
        if (invented is not null) return (null, $"stated a number ({invented}) that is not in the sources");
        return (new Citation(p.DocId, p.MatterId, p.Title, p.Page, quote.Trim()), null);
    }
}

public sealed class Model(HttpClient http, IConfiguration config)
{
    private readonly string _url = (config["LLM_GATEWAY_URL"] ?? "").TrimEnd('/');

    public async Task<Draft> Answer(string question, IReadOnlyList<Passage> passages, string visitor, CancellationToken ct)
    {
        if (_url.Length == 0) return Quoting.Extract(question, passages, "No model is configured.");
        try
        {
            var sources = string.Join("\n", passages.Select((p, i) => $"[{i + 1}] {p.Title}, page {p.Page}: {p.Text}"));
            using var req = new HttpRequestMessage(HttpMethod.Post, _url + "/v1/chat/completions")
            {
                Content = JsonContent.Create(new
                {
                    temperature = 0,
                    max_tokens = 160,
                    messages = new object[]
                    {
                        new { role = "system", content = "Answer only from the numbered sources. Reply with JSON only: {\"answer\": one short sentence, \"source\": number, \"quote\": one sentence copied exactly from that source}." },
                        new { role = "user", content = $"Sources:\n{sources}\n\nQuestion: {question}" },
                    },
                }),
            };
            if (visitor.Length > 0) req.Headers.TryAddWithoutValidation("x-visitor-id", visitor);
            using var res = await http.SendAsync(req, ct);
            if (!res.IsSuccessStatusCode)
                return Quoting.Extract(question, passages, $"The model gateway answered {(int)res.StatusCode}.");
            using var doc = JsonDocument.Parse(await res.Content.ReadAsStringAsync(ct));
            var root = doc.RootElement;
            var tier = root.TryGetProperty("x_tier", out var t) ? t.GetString() : null;
            if (tier == "mock" || tier == "offline")
                return Quoting.Extract(question, passages, "The gateway only had its offline text.");
            var name = root.TryGetProperty("model", out var m) ? m.GetString() : "model";
            var content = root.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "";
            int start = content.IndexOf('{'), end = content.LastIndexOf('}');
            if (start < 0 || end <= start) return Quoting.Extract(question, passages, "The model reply was not usable.");
            using var body = JsonDocument.Parse(content[start..(end + 1)]);
            var answer = body.RootElement.GetProperty("answer").GetString() ?? "";
            var s = body.RootElement.GetProperty("source");
            var source = s.ValueKind == JsonValueKind.Number ? s.GetInt32() : int.Parse(s.GetString()!.Trim('[', ']'));
            var (citation, problem) = Quoting.Check(answer, source, body.RootElement.GetProperty("quote").GetString() ?? "", passages);
            return citation is null
                ? Quoting.Extract(question, passages, $"The model answer was rejected: it {problem}.")
                : new Draft(answer, [citation], $"{name} (tier: {tier ?? "unknown"}), citation verified", null);
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or KeyNotFoundException
                                      or InvalidOperationException or FormatException or IndexOutOfRangeException)
        {
            ct.ThrowIfCancellationRequested();
            return Quoting.Extract(question, passages, "The model did not answer usably in time.");
        }
    }
}
