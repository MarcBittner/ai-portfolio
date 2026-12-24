using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace Workbench;

public record Check(string Name, bool Passed, string Detail);

public record Draft(string Source, string? Fallback, string? System, Settings? Settings, List<Check> Checks, bool Accepted, bool SecretRemoved);

public static partial class Drafting
{
    public const string Prompt =
        "You configure one job-scheduler connector from a customer's note. Reply with JSON only, with exactly these keys: " +
        "system (snowflake, databricks, airflow or erp), target (the object the note names to run), timeoutMinutes, pollSeconds, " +
        "maxAttempts, partialIsWarning (true or false). Use timeoutMinutes 30, pollSeconds 30, maxAttempts 4 and " +
        "partialIsWarning false. Set partialIsWarning true when the note says rejected rows should warn. Convert hours to minutes.";

    [GeneratedRegex(@"\b(password|passwd|pwd|token|secret|api[ _-]?key)\b(\s*(is|=|:)\s*)(""[^""]*""|\S+)", RegexOptions.IgnoreCase)]
    private static partial Regex Secretish();

    public static (string Text, bool Removed) Redact(string note)
    {
        var clean = Secretish().Replace(note, "$1$2[removed]");
        return (clean, clean != note);
    }

    public static async Task<Draft> Make(string note, Func<string, string, Task<(string Text, string Label)>>? model)
    {
        var (clean, removed) = Redact(note);
        var reason = "No model is configured";
        if (model is not null)
        {
            try
            {
                var (text, label) = await model(Prompt, clean);
                if (Parse(text) is { } p) return await Verify(label, null, p.System, p.Settings, clean, removed);
                reason = "The model did not return the settings as JSON";
            }
            catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException or InvalidOperationException or KeyNotFoundException)
            {
                reason = "The model did not answer in time";
            }
        }
        var rules = FromRules(clean);
        return rules is null
            ? new("Keyword rules (no model)", reason, null, null, [new("System named", false, "The note names none of Snowflake, Databricks, Airflow or the ERP.")], false, removed)
            : await Verify("Keyword rules (no model)", reason, rules.Value.System, rules.Value.Settings, clean, removed);
    }

    private static (string System, Settings Settings)? Parse(string text)
    {
        var from = text.IndexOf('{');
        var to = text.LastIndexOf('}');
        if (from < 0 || to <= from) return null;
        try
        {
            using var doc = JsonDocument.Parse(text[from..(to + 1)]);
            var r = doc.RootElement;
            var system = r.GetProperty("system").GetString()?.ToLowerInvariant() ?? "";
            if (Connector.All.All(c => c.Id != system)) return null;
            var d = Settings.Default(system);
            return (system, d with
            {
                Target = r.GetProperty("target").ToString(),
                TimeoutMinutes = r.GetProperty("timeoutMinutes").GetInt32(),
                PollSeconds = r.GetProperty("pollSeconds").GetInt32(),
                MaxAttempts = r.GetProperty("maxAttempts").GetInt32(),
                PartialIsWarning = r.GetProperty("partialIsWarning").GetBoolean()
            });
        }
        catch (Exception e) when (e is JsonException or InvalidOperationException or KeyNotFoundException or FormatException)
        {
            return null;
        }
    }

    public static (string System, Settings Settings)? FromRules(string note)
    {
        var low = note.ToLowerInvariant();
        var system = low.Contains("snowflake") ? "snowflake" : low.Contains("databricks") ? "databricks"
            : low.Contains("airflow") ? "airflow" : low.Contains("erp") ? "erp" : null;
        if (system is null) return null;
        var d = Settings.Default(system);
        int? Number(string pattern) => Regex.Match(low, pattern) is { Success: true } m && int.TryParse(m.Groups[1].Value, out var n) ? n : null;
        var minutes = Number(@"(\d+)\s*hours?") * 60 ?? Number(@"(\d+)\s*minutes?") ?? d.TimeoutMinutes;
        var target = Regex.Match(note, @"\b[A-Za-z0-9]+(?:[_.][A-Za-z0-9]+)+\b|\bjob \d+\b") is { Success: true } t ? t.Value : d.Target;
        return (system, d with
        {
            Target = target,
            TimeoutMinutes = minutes,
            PollSeconds = Number(@"every (\d+)\s*seconds?") ?? d.PollSeconds,
            MaxAttempts = Number(@"(\d+)\s*(?:attempts|tries)") ?? d.MaxAttempts,
            PartialIsWarning = low.Contains("warn")
        });
    }

    private static async Task<Draft> Verify(string source, string? fallback, string system, Settings s, string note, bool removed)
    {
        var d = Settings.Default(system);
        var numbers = Regex.Matches(note, @"\d+").Select(m => m.Value).ToHashSet();
        bool Stated(int value, int standard) => value == standard || numbers.Contains($"{value}") || (value % 60 == 0 && numbers.Contains($"{value / 60}"));
        var invented = new List<string>();
        if (!Stated(s.TimeoutMinutes, d.TimeoutMinutes)) invented.Add($"timeout {s.TimeoutMinutes}");
        if (!Stated(s.PollSeconds, d.PollSeconds)) invented.Add($"poll {s.PollSeconds}");
        if (!Stated(s.MaxAttempts, d.MaxAttempts)) invented.Add($"attempts {s.MaxAttempts}");
        var inRange = s.TimeoutMinutes is >= 1 and <= 1440 && s.PollSeconds is >= 5 and <= 600 && s.MaxAttempts is >= 1 and <= 10;
        var named = s.Target == d.Target || note.Contains(s.Target, StringComparison.OrdinalIgnoreCase);
        List<Check> checks =
        [
            new("Values are in range", inRange, "timeout 1 to 1440 minutes, poll 5 to 600 seconds, 1 to 10 attempts"),
            new("Numbers come from the note", invented.Count == 0, invented.Count == 0 ? "Every changed number is in the note." : $"Not in the note: {string.Join(", ", invented)}"),
            new("Target comes from the note", named, s.Target),
            new("Warning rule matches the note", s.PartialIsWarning == note.Contains("warn", StringComparison.OrdinalIgnoreCase),
                s.PartialIsWarning ? "Rejected rows warn" : "Rejected rows fail the job")
        ];
        if (inRange) checks.AddRange(await Contract(system, s));
        return new(source, fallback, system, s, checks, inRange && checks.All(c => c.Passed), removed);
    }

    /// <summary>The same eight situations every connector setting has to survive before it is accepted.</summary>
    public static async Task<List<Check>> Contract(string system, Settings s)
    {
        var checks = new List<Check>();
        foreach (var (fault, title) in Faults.All)
        {
            var r = await Engine.Run(Connector.Get_(system), s, fault, "contract");
            var expected = fault switch
            {
                "job_fails" => Exit.Failed,
                "job_hangs" => Exit.TimedOut,
                "new_state" => Exit.UnknownState,
                // Airflow has no partial state to report.
                "rows_rejected" => system == "airflow" ? Exit.Success : s.PartialIsWarning ? Exit.Warning : Exit.Failed,
                _ => Exit.Success
            };
            var passed = r.ExitCode == expected && r.RemoteRuns == 1;
            checks.Add(new(title, passed, $"exit {r.ExitCode}, {r.RemoteRuns} remote run{(r.RemoteRuns == 1 ? "" : "s")}{(passed ? "" : $" (wanted exit {expected}, 1 run)")}"));
        }
        return checks;
    }
}
