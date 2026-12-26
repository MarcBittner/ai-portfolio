using System.Net;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace SafeRepro;

/// <summary>By is "model" or "rules". Note says why.</summary>
public sealed record Diagnosis(string By, string Note, int Line, string Cause, string Change);

/// <summary>Sends the pack, and only the pack and the source, to a model. Its answer is checked, else fixed rules answer.</summary>
public sealed class Agent(HttpClient http, IConfiguration settings)
{
    private const int Longest = 500;

    private static readonly string Order =
        "You read a bug report for a C# method and its source. Answer with JSON only: {\"line\": number of the line in Intake.cs to change, "
        + "\"method\": its method, \"cause\": why it fails, at most two sentences, \"change\": what to change, at most two sentences}.";

    public static string Prompt(string pack) => pack + "\n## Intake.cs\n\n"
        + string.Join("\n", Source.Broken.TrimEnd().Split('\n').Select((l, i) => $"{i + 1,3} {l}"));

    public async Task<Diagnosis> Ask(Handoff h, CancellationToken stop)
    {
        var url = settings["LLM_GATEWAY_URL"]?.TrimEnd('/') ?? "";
        if (url == "")
        {
            return Rules(h, "No model is connected, so fixed rules answer.");
        }
        try
        {
            using var limit = CancellationTokenSource.CreateLinkedTokenSource(stop);
            limit.CancelAfter(TimeSpan.FromSeconds(25));
            var body = new JsonObject
            {
                ["max_tokens"] = 400,
                ["temperature"] = 0,
                ["messages"] = new JsonArray(
                    new JsonObject { ["role"] = "system", ["content"] = Order },
                    new JsonObject { ["role"] = "user", ["content"] = Prompt(h.Pack) }),
            };
            if (settings["LLM_MODEL"] is { Length: > 0 } model)
            {
                body["model"] = model;
            }
            using var request = new HttpRequestMessage(HttpMethod.Post, url + "/v1/chat/completions")
            {
                Content = new StringContent(body.ToJsonString(), Encoding.UTF8, "application/json"),
            };
            if (settings["LLM_API_KEY"] is { Length: > 0 } key)
            {
                request.Headers.Authorization = new("Bearer", key);
            }
            using var answer = await http.SendAsync(request, limit.Token);
            if (!answer.IsSuccessStatusCode)
            {
                return Rules(h, answer.StatusCode == HttpStatusCode.TooManyRequests ? "The model has no calls left for now, so fixed rules answer."
                    : $"The model answered with error {(int)answer.StatusCode}, so fixed rules answer.");
            }
            var said = JsonNode.Parse(await answer.Content.ReadAsStringAsync(limit.Token));
            if ((string?)said?["x_tier"] == "offline")
            {
                return Rules(h, "The model is offline, so fixed rules answer.");
            }
            return Check(h, (string?)said?["choices"]?[0]?["message"]?["content"] ?? "", (string?)said?["x_label"] ?? (string?)said?["model"] ?? "");
        }
        catch (Exception e) when (e is HttpRequestException or OperationCanceledException or UriFormatException or NotSupportedException && !stop.IsCancellationRequested)
        {
            return Rules(h, "The model did not answer, so fixed rules answer.");
        }
        catch (Exception e) when (e is JsonException or InvalidOperationException or FormatException or ArgumentException)
        {
            return Rules(h, "The model sent something that is not an answer, so fixed rules answer.");
        }
    }

    private static Diagnosis Check(Handoff h, string text, string name)
    {
        int from = text.IndexOf('{'), to = text.LastIndexOf('}');
        if (from < 0 || to < from)
        {
            return Rules(h, "The model sent something that is not an answer, so fixed rules answer.");
        }
        var said = JsonNode.Parse(text[from..(to + 1)]);
        var line = (int?)said?["line"] ?? 0;
        var cause = ((string?)said?["cause"] ?? "").Trim();
        var change = ((string?)said?["change"] ?? "").Trim();
        if (cause == "" || change == "" || cause.Length > Longest || change.Length > Longest)
        {
            return Rules(h, "The model's answer has no cause or no change, or is too long. Fixed rules answer.");
        }
        var method = h.Outcome!.Method;
        var start = Source.LineOf($" {method}(string") is var s && Source.Broken.Contains($" {method}(string", StringComparison.Ordinal) ? s : Source.LineOf($" {method}(");
        var end = start + Source.Method(Source.Broken, method).Split('\n').Length - 1;
        if (line < start || line > end)
        {
            return Rules(h, $"The model points at line {line}. The failure is in {method}(), lines {start} to {end}. Its answer was refused, and fixed rules answer.");
        }
        return new("model", "Written by a model" + (name == "" ? "" : $" ({(name.Length > 60 ? name[..60] : name)})")
            + $". Checked: the line it names is in {method}(), where the failure is. Whether the cause is right, a person has to judge.", line, cause, change);
    }

    public static Diagnosis Rules(Handoff h, string note)
    {
        var o = h.Outcome!;
        var needs = h.Kept.Count == 0 ? "It fails with placeholders too, so the text itself is not what matters."
            : "It fails only when these hold: " + string.Join("; ", h.Kept.Select(k => $"{k.Field.ToLowerInvariant()}, {k.Trait}")) + ".";
        return new("rules", note, o.Line, $"{o.Where}. {needs}",
            $"Read “{Source.Line(o.Line)}” with these values, and make {o.Method}() handle them.");
    }
}
