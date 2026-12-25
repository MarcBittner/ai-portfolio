using System.Net.Http.Json;
using System.Reflection;
using System.Text.Json;
using System.Text.RegularExpressions;
using QueryReview.Clinic;

namespace QueryReview;

public record NextAsk(string Task, string? Today, string Code, List<Kept>? Kept, List<string>? Intended);

public record Next(string Source, string Title, string Code, string Why);

/// <summary>Gets the next attempt: from a language model when one is connected, else the one prepared for the sample.</summary>
public sealed partial class Agent(HttpClient http, IConfiguration config)
{
    const int CallsADay = 150;
    static readonly object Gate = new();
    static DateOnly _day;
    static int _calls;

    public static readonly string Schema = string.Join('\n', new[] { typeof(Patient), typeof(Membership), typeof(LabOrder), typeof(LabResult), typeof(Encounter), typeof(Prescription), typeof(Fill) }
        .Select(t => $"class {t.Name} {{ {string.Join("; ", t.GetProperties().Select(p => $"{Name(p)} {p.Name}"))} }}")
        .Concat(new[] { typeof(ReviewRow), typeof(RefillRow), typeof(VisitRow) }.Select(t => $"record {t.Name}({string.Join(", ", t.GetProperties().Select(p => $"{Name(p)} {p.Name}"))})")));

    static string Name(PropertyInfo p)
    {
        var maybe = new NullabilityInfoContext().Create(p).ReadState == NullabilityState.Nullable ? "?" : "";
        var t = Nullable.GetUnderlyingType(p.PropertyType) ?? p.PropertyType;
        if (t.IsGenericType) return $"List<{t.GetGenericArguments()[0].Name}>";
        return (t.Name switch { "Int32" => "int", "String" => "string", "Double" => "double", "Boolean" => "bool", var n => n }) + maybe;
    }

    static bool MayCall()
    {
        lock (Gate)
        {
            var today = DateOnly.FromDateTime(DateTime.UtcNow);
            if (_day != today) (_day, _calls) = (today, 0);
            return ++_calls <= CallsADay;
        }
    }

    public async Task<Next> NextAttempt(CareTask task, NextAsk ask, string brief, CancellationToken stop)
    {
        var why = "No model is connected.";
        if (config["LLM_GATEWAY_URL"] is { Length: > 0 } address)
        {
            if (!MayCall()) why = "Today's model calls are used up.";
            else
            {
                try
                {
                    var code = await AskModel(address, task, ask.Today ?? task.Today, ask.Code, brief, stop);
                    using (new Prepared(code, task.Row)) { }
                    return new("model", "Written by the model just now", code, "");
                }
                catch (NotAllowed e) { why = "The model's code was not taken over: " + e.Message; }
                catch (Exception e) when (e is HttpRequestException or JsonException or InvalidOperationException or KeyNotFoundException or IndexOutOfRangeException or UriFormatException or NotSupportedException
                    || (e is OperationCanceledException && !stop.IsCancellationRequested))
                { why = "The model did not give a usable answer."; }
            }
        }
        var at = task.Attempts.FindIndex(a => Same(a.Code, ask.Code));
        if (at >= 0 && at + 1 < task.Attempts.Count) return new("prepared", task.Attempts[at + 1].Title, task.Attempts[at + 1].Code, why);
        return new("none", "", "", why + " Copy the brief to your coding agent and paste its answer into the change.");
    }

    static bool Same(string a, string b) => Space().Replace(a, "") == Space().Replace(b, "");

    async Task<string> AskModel(string address, CareTask task, string today, string code, string brief, CancellationToken stop)
    {
        using var limit = CancellationTokenSource.CreateLinkedTokenSource(stop);
        limit.CancelAfter(TimeSpan.FromSeconds(40));
        var root = address.TrimEnd('/');
        using var request = new HttpRequestMessage(HttpMethod.Post, (root.EndsWith("/v1") ? root : root + "/v1") + "/chat/completions");
        if (config["LLM_API_KEY"] is { Length: > 0 } key) request.Headers.Authorization = new("Bearer", key);
        request.Content = JsonContent.Create(new
        {
            model = config["LLM_MODEL"] ?? "default",
            max_tokens = 1200,
            messages = new object[]
            {
                new { role = "system", content = "You are a senior C# developer. Rewrite the body of one method that uses EF Core 8. Answer with one C# code block that holds the method body only: no class, no signature, no usings, no raw SQL, no loops except foreach, no from ... select syntax.\n\nThe model:\n" + Schema },
                new { role = "user", content = $"{task.Signature}\n\nThe method today:\n{today}\n\nYour last attempt:\n{code}\n\nThe review:\n{brief}" },
            },
        });
        using var answer = await http.SendAsync(request, limit.Token);
        answer.EnsureSuccessStatusCode();
        var text = (await answer.Content.ReadFromJsonAsync<JsonElement>(limit.Token)).GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "";
        var block = Block().Match(text);
        return (block.Success ? block.Groups[1].Value : text).Trim();
    }

    [GeneratedRegex("```(?:csharp|cs|c#)?\\s*\\n(.*?)```", RegexOptions.Singleline | RegexOptions.IgnoreCase)] private static partial Regex Block();
    [GeneratedRegex("\\s+")] private static partial Regex Space();
}
