using System.Net.Http.Json;
using System.Text.Json;

namespace Packager;

public record Choice(string Tool, string ChosenBy, string? Note);

public interface IPlanner
{
    Task<Choice> Next(Run run, CancellationToken ct);
}

public sealed class RulePlanner : IPlanner
{
    public static string Pick(Run r)
    {
        if (r.Facts is null) return Tools.Read;
        if (r.Facts.Engine == "unknown" && r.Facts.StatedArgs is null) return Tools.HandOff;
        if (!r.Recalled) return Tools.Recall;
        if (r.Neighbours is null) return Tools.Search;
        if (r.Package is null) return Tools.Draft;
        if (r.Test is null) return Tools.Test;
        if (r.Test.Passed) return Tools.Approval;
        return r.Unfixable || r.Attempts >= 4 ? Tools.HandOff : Tools.Repair;
    }

    public Task<Choice> Next(Run run, CancellationToken ct) => Task.FromResult(new Choice(Pick(run), "rules", null));
}

/// <summary>Asks a model for the next tool. The reply is used only if that tool's precondition holds.</summary>
public sealed class ModelPlanner(HttpClient http, string gateway) : IPlanner
{
    private const string System =
        "You run a software packaging agent. Each tool has one condition. Reply with JSON only: {\"tool\":\"<name>\"}.\n" +
        "- read_release_note: when the release note has not been read\n" +
        "- recall_memory: when the note is read and memory has not been checked\n" +
        "- search_catalog: when memory is checked and similar apps have not been searched\n" +
        "- draft_package: when similar apps are found and no package exists\n" +
        "- test_in_sandbox: when a package exists and is untested\n" +
        "- repair_package: when the sandbox test failed\n" +
        "- request_approval: when the sandbox test passed\n" +
        "- hand_to_engineer: when a person has to take over";

    private int _failures;

    public async Task<Choice> Next(Run run, CancellationToken ct)
    {
        var expected = RulePlanner.Pick(run);
        Choice Fallback(string why) => new(expected, "rules", why);
        if (gateway.Length == 0) return Fallback("No model is configured.");
        if (_failures >= 2) return Fallback("The model is not answering, so the rules finish the run.");
        try
        {
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
            timeout.CancelAfter(TimeSpan.FromSeconds(12));
            using var res = await http.PostAsJsonAsync(gateway.TrimEnd('/') + "/v1/chat/completions", new
            {
                temperature = 0,
                max_tokens = 80,
                messages = new[] { new { role = "system", content = System }, new { role = "user", content = $"Condition that is true now: {run.Condition()}." } },
            }, timeout.Token);
            if (!res.IsSuccessStatusCode) { _failures++; return Fallback($"The model gateway answered {(int)res.StatusCode}."); }
            using var doc = JsonDocument.Parse(await res.Content.ReadAsStringAsync(timeout.Token));
            var root = doc.RootElement;
            var tier = root.TryGetProperty("x_tier", out var t) ? t.GetString() : null;
            if (tier is "mock" or "offline") { _failures = 2; return Fallback("The gateway only had offline text."); }
            var model = root.TryGetProperty("model", out var m) ? m.GetString()! : "model";
            var text = root.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString() ?? "";
            int a = text.IndexOf('{'), b = text.LastIndexOf('}');
            if (a < 0 || b <= a) return Fallback("The model reply was not JSON.");
            using var body = JsonDocument.Parse(text[a..(b + 1)]);
            var tool = body.RootElement.GetProperty("tool").GetString() ?? "";
            return Tools.Allowed(run, tool)
                ? new Choice(tool, model, null)
                : Fallback($"The model asked for '{tool}', which is not allowed at this step.");
        }
        catch (Exception e) when (e is HttpRequestException or OperationCanceledException or JsonException or KeyNotFoundException or InvalidOperationException)
        {
            if (ct.IsCancellationRequested) throw;
            _failures++;
            return Fallback("The model did not answer in time.");
        }
    }
}
