using System.Globalization;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace SafeContact.Domain;

/// <summary>A model may add a limit. It may not add a permission, and it may not mark a sentence as read.</summary>
public static class ModelCheck
{
    public static readonly string[] Recipients = ["caseworker", "partner", "caregiver", "everyone"];
    static readonly string[] Plain = ["phone_off", "email_off", "no_calls"];

    public static ReadResult Merge(string text, ReadResult rules, string reply, out List<string> rejected)
    {
        rejected = [];
        var limits = new List<Reading>(rules.Limits);
        try
        {
            using var doc = JsonDocument.Parse(reply);
            if (doc.RootElement.ValueKind != JsonValueKind.Object || !doc.RootElement.TryGetProperty("limits", out var list) || list.ValueKind != JsonValueKind.Array)
            {
                rejected.Add("The reply was not in the agreed form.");
                return rules;
            }
            foreach (var e in list.EnumerateArray().Take(12))
            {
                string kind = Str(e, "kind"), value = Str(e, "value"), quote = Str(e, "quote").Trim();
                if (Fault(text, kind, value, quote) is { } why) { rejected.Add(why); continue; }
                if (!limits.Any(l => l.Kind == kind && l.Value == value)) limits.Add(new(kind, value, quote, "model"));
            }
        }
        catch (JsonException)
        {
            rejected.Add("The reply was not in the agreed form.");
            return rules;
        }
        return rules with { Limits = limits };
    }

    static string Str(JsonElement e, string name) =>
        e.ValueKind == JsonValueKind.Object && e.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString()! : "";

    static string? Fault(string text, string kind, string value, string quote)
    {
        if (kind.EndsWith("_ok")) return "A permission. A model may not give one.";
        if (quote.Length < 4 || !Squash(text).Contains(Squash(quote), StringComparison.OrdinalIgnoreCase)) return "A quote that is not in the message.";
        if (Plain.Contains(kind)) return value == "" ? null : "A value where none belongs.";
        if (kind == "keep_from") return Recipients.Contains(value) ? null : "A receiver this desk does not have.";
        if (kind == "withhold") return Seed.Labels.ContainsKey(value) ? null : "A field this desk does not have.";
        if (kind is "text_until" or "text_from")
        {
            if (!TimeOnly.TryParseExact(value, "HH:mm", CultureInfo.InvariantCulture, DateTimeStyles.None, out var t)) return "A time that does not exist.";
            var hours = Regex.Matches(quote, @"\d{1,2}").Select(m => int.Parse(m.Value));
            return hours.Any(h => h == t.Hour || h == (t.Hour + 11) % 12 + 1) ? null : "A time the quote does not name.";
        }
        return "A kind of limit this desk does not know.";
    }

    static string Squash(string s) => Regex.Replace(s.Replace('’', '\''), @"\s+", " ").Trim();
}

/// <summary>A phone shows messages on its lock screen, so the wording must not say what the help is about.</summary>
public static class WordingCheck
{
    public const string StopLine = " Reply STOP to end texts.";
    static readonly string[] Telling =
        ["juniper row", "housing", "shelter", "bed", "foster", "case", "caseworker", "case worker", "social worker", "court", "agency", "placement", "group home", "homeless", "runaway", "abuse", "pregnant", "pregnancy", "clinic", "therapy", "therapist", "health", "police"];
    static readonly string[] Promises = ["promise", "guarantee", "guaranteed", "definitely", "approved", "for sure"];

    public static List<string> Problems(string? draft)
    {
        var problems = new List<string>();
        var text = new string((draft ?? "").Normalize(NormalizationForm.FormKC).Where(c => CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.Format).ToArray());
        text = Regex.Replace(text, @"\s+", " ").Trim();
        if (text == "") return ["The message is empty."];
        foreach (var w in Telling) if (Has(text, w)) problems.Add($"\"{w}\" tells whoever holds the phone what this is about.");
        foreach (var w in Promises) if (Has(text, w)) problems.Add($"\"{w}\" says more than we know.");
        if (Regex.IsMatch(text, @"(?i)https?:|www\.|\b[\w-]+\.(?:com|org|net|dev|ly|io)\b")) problems.Add("A link can be opened by anyone who holds the phone.");
        if (text.Length + StopLine.Length > 160) problems.Add($"With the STOP line it has {text.Length + StopLine.Length} characters. One text holds 160.");
        return problems;
    }

    static bool Has(string text, string word) => Regex.IsMatch(text, $@"(?i)\b{Regex.Escape(word)}(?:s|es)?\b");
}
