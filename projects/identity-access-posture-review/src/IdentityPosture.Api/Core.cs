using System.Reflection;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace IdentityPosture.Api;

public record Rule(string Id, string Title, string Field, string Op, JsonElement Value, string Sev, string Why, string Fix);
public record Case(string Id, string Title, string Expected, Dictionary<string, JsonElement> Facts);
public record Guided(string Id, string Label);
public record Spec(string Name, string Title, string Tagline, string Intro, List<Guided> Guided, List<Rule> Rules, List<Case> Cases);
public record RuleResult(string Id, string Title, string Sev, string Status, string Evidence, string Why, string Fix);
public record CheckResult(string Verdict, List<RuleResult> Results, List<string> Failed, List<string> Unknown);
public record Verification(bool Valid, string Reason, List<string> Cites);

public static partial class Core
{
    private static readonly JsonSerializerOptions Web = new(JsonSerializerDefaults.Web);

    public static string Resource(string name)
    {
        using var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(name)!;
        using var r = new StreamReader(s);
        return r.ReadToEnd();
    }

    public static readonly Spec Spec = JsonSerializer.Deserialize<Spec>(Resource("spec.json"), Web)!;

    private static bool IsNum(JsonElement e) => e.ValueKind == JsonValueKind.Number;

    private static bool Eq(JsonElement a, JsonElement b) => a.ValueKind switch
    {
        JsonValueKind.Number => IsNum(b) && a.GetDouble() == b.GetDouble(),
        JsonValueKind.String => b.ValueKind == JsonValueKind.String && a.GetString() == b.GetString(),
        JsonValueKind.True or JsonValueKind.False => a.ValueKind == b.ValueKind,
        _ => false,
    };

    private static bool? Apply(string op, JsonElement got, JsonElement want)
    {
        switch (op)
        {
            case "eq": return Eq(got, want);
            case "ne": return !Eq(got, want);
            case "in": return want.EnumerateArray().Any(x => Eq(got, x));
            case "notin": return !want.EnumerateArray().Any(x => Eq(got, x));
        }
        if (!IsNum(got) || !IsNum(want)) return null;
        double a = got.GetDouble(), b = want.GetDouble();
        return op switch { "lt" => a < b, "le" => a <= b, "gt" => a > b, "ge" => a >= b, _ => throw new ArgumentException($"unknown op {op}") };
    }

    public static RuleResult EvaluateRule(Rule r, IReadOnlyDictionary<string, JsonElement> facts)
    {
        if (!facts.TryGetValue(r.Field, out var got) || got.ValueKind is JsonValueKind.Null or JsonValueKind.Undefined)
            return new RuleResult(r.Id, r.Title, r.Sev, "unknown", $"{r.Field}: not provided", r.Why, r.Fix);
        var ok = Apply(r.Op, got, r.Value);
        if (ok is null)
            return new RuleResult(r.Id, r.Title, r.Sev, "unknown", $"{r.Field}: expected a number, got {got.GetRawText()}", r.Why, r.Fix);
        return new RuleResult(r.Id, r.Title, r.Sev, ok.Value ? "pass" : "fail",
            $"{r.Field} = {got.GetRawText()} (needs {r.Op} {r.Value.GetRawText()})", r.Why, r.Fix);
    }

    public static CheckResult Check(IReadOnlyDictionary<string, JsonElement> facts)
    {
        var results = Spec.Rules.Select(r => EvaluateRule(r, facts)).ToList();
        var fails = results.Where(r => r.Status == "fail").ToList();
        var unknown = results.Where(r => r.Status == "unknown").ToList();
        var verdict = unknown.Count > 0 ? "needs-info"
            : fails.Any(r => r.Sev == "block") ? "block"
            : fails.Count > 0 ? "review" : "pass";
        return new CheckResult(verdict, results, fails.Select(r => r.Id).ToList(), unknown.Select(r => r.Id).ToList());
    }

    public static string OfflineNarrative(CheckResult res)
    {
        if (res.Verdict == "needs-info")
            return $"NEEDS INFO: the decision cannot be made without the missing facts behind {string.Join(", ", res.Unknown.Select(i => $"[{i}]"))}. Nothing is approved or blocked yet.";
        if (res.Verdict == "pass") return "PASS: every rule holds on the facts given. No change needed.";
        var bad = res.Results.Where(r => r.Status == "fail").Take(3).ToList();
        var why = string.Join(" ", bad.Select(r => $"[{r.Id}] {r.Why}"));
        var fix = string.Join(" ", bad.Select(r => $"[{r.Id}] {r.Fix}"));
        return $"{res.Verdict.ToUpperInvariant()}: {why} FIX: {fix}";
    }

    public const string SystemPrompt =
        "You are a careful reviewer. Use only the failing rules given, cite them as [R1]-style ids. " +
        "Reply with exactly two lines:\nWHY: one sentence citing the rule ids\nFIX: one concrete next step citing the rule id";

    public static string BuildPrompt(string caseTitle, CheckResult res)
    {
        var lines = string.Join("\n", res.Results.Where(r => r.Status == "fail").Select(r => $"[{r.Id}] {r.Title}: {r.Evidence}"));
        return $"{caseTitle}\nVerdict from code: {res.Verdict}\nFailing rules:\n{lines}";
    }

    [GeneratedRegex(@"\[(R\d+)\]")]
    private static partial Regex Cite();

    public static Verification Verify(string text, ISet<string> valid)
    {
        var cites = Cite().Matches(text).Select(m => m.Groups[1].Value).ToList();
        if (cites.Count == 0) return new Verification(false, "no rule ids cited", cites);
        var bad = cites.Where(c => !valid.Contains(c)).Distinct().Order().ToList();
        if (bad.Count > 0) return new Verification(false, $"cited ids not among the failing rules: {string.Join(", ", bad)}", cites);
        return new Verification(true, "every cited id is a failing rule shown above", cites.Distinct().Order().ToList());
    }
}
