using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace PayerDoc.Api;

public record Doc(string Id, string Kind, string Title, string Text);
public record Hit(string Token, string Type, string Original);
public record Tier(string Name, string Model, decimal InPerM, decimal OutPerM);
public record Route(string Tier, string Model, string Reason, int InTokens, int OutTokens, decimal Cost, decimal LargeCost);
public record Audit(string DocHash, string Tier, int InTokens, int Redactions, bool Leak);
public record Result(Doc Doc, string Scrubbed, List<Hit> Hits, bool Leak, Route? Route, string Summary, string Source, Audit Audit);

public static class Core
{
    public static readonly Tier[] Tiers =
    [
        new("small", "small-fast", 0.25m, 1.25m),
        new("mid", "mid-balanced", 3m, 15m),
        new("large", "large-reasoning", 15m, 75m),
    ];

    static readonly (string Type, Regex Rx)[] Patterns =
    [
        ("SSN", new Regex(@"\b\d{3}-\d{2}-\d{4}\b")),
        ("MEMBER_ID", new Regex(@"\b[A-Z]{3}\d{8}\b")),
        ("MRN", new Regex(@"\bMRN[- ]?\d{6,}\b")),
        ("DOB", new Regex(@"\b(0?[1-9]|1[0-2])/(0?[1-9]|[12]\d|3[01])/(19|20)\d{2}\b")),
        ("PHONE", new Regex(@"\(?\b\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b")),
        ("EMAIL", new Regex(@"\b[\w.+-]+@[\w-]+\.[\w.]+\b")),
        ("NAME", new Regex(@"(?<=\b(?:Patient|Member|Dr\.|Provider): |I'm )[A-Z][a-z]+ [A-Z][a-z]+")),
    ];

    static readonly Regex Code = new(@"\b(?:CPT \d{5}|ICD-10 [A-Z]\d{2}(?:\.\d{1,2})?)\b");

    public static readonly List<Doc> Docs =
    [
        new("d1", "eligibility", "Eligibility check",
            "Member: Dana Whitfield, member ID WHP48213377, DOB 4/12/1981. Is the member active on 2026-11-01? Phone (206) 555-0142."),
        new("d2", "prior-auth", "Prior authorization request",
            "Patient: Ruth Okafor, MRN-0048213, DOB 9/3/1957, member ID WHP90412288. Provider: Anil Rao requests prior authorization for CPT 72148 (MRI lumbar spine without contrast) for ICD-10 M54.16, radiculopathy lumbar region. Six weeks of conservative therapy documented: physical therapy, NSAIDs. Neurological deficit: left foot weakness. Contact 425-555-0199."),
        new("d3", "appeal", "Denial appeal letter",
            "Member: Marcus Liang, SSN 512-44-9087, member ID WHP22750914. Provider: Elena Soto appeals the denial of CPT 27447 (total knee arthroplasty) for ICD-10 M17.11. The denial cites no failed conservative treatment, but the chart shows 14 months of injections and bracing with a documented decline in function, BMI 31, and a plan consistent with the plan's own medical policy section 4.2. We request peer-to-peer review and reconsideration under the plan's appeal timeline. Reply to e.soto@clinic-example.org."),
        new("d4", "member-message", "Member message",
            "Hi, I'm Priya Natarajan (member ID WHP71836420). My card was lost. Please mail a new one. My number is 310-555-0176."),
        new("d5", "claim-note", "Claim adjudication note",
            "Claim for Patient: Tomas Greene, MRN 00771254, CPT 99214 and CPT 93000 billed same day, ICD-10 I10. Modifier 25 missing on the E/M line. Check whether the ECG is separately payable under the contract and whether the visit meets level 4 medical decision making."),
        new("d6", "triage", "Care-gap outreach list note",
            "Patient: Hannah Brooks, DOB 11/30/1969, member ID WHP33907751, overdue for ICD-10 E11.9 diabetes A1c test. Draft a plain-language reminder at a sixth-grade reading level."),
    ];

    public static int Tokens(string s) => Math.Max(1, (s.Length + 3) / 4);

    public static (string Scrubbed, List<Hit> Hits) Scrub(string text)
    {
        var hits = new List<Hit>();
        var counts = new Dictionary<string, int>();
        var s = text;
        foreach (var (type, rx) in Patterns)
        {
            s = rx.Replace(s, m =>
            {
                counts[type] = counts.GetValueOrDefault(type) + 1;
                var token = $"[{type}_{counts[type]}]";
                hits.Add(new Hit(token, type, m.Value));
                return token;
            });
        }
        return (s, hits);
    }

    public static bool Leaks(string scrubbed) => Patterns.Any(p => p.Rx.IsMatch(scrubbed));

    public static Route Plan(Doc d, string scrubbed)
    {
        var tin = Tokens(scrubbed) + 40;
        var codes = Code.Matches(scrubbed).Count;
        string tier, reason;
        if (d.Kind is "eligibility" or "member-message") { tier = "small"; reason = "lookup or form reply, no clinical reasoning"; }
        else if (d.Kind is "appeal" || (d.Kind == "prior-auth" && tin > 200)) { tier = "large"; reason = "long clinical argument that must be weighed against policy"; }
        else { tier = "mid"; reason = codes > 0 ? "coded claim or note that needs rule checking" : "short drafting task"; }
        var tout = tier switch { "small" => 40, "mid" => 120, _ => 250 };
        var t = Tiers.First(x => x.Name == tier);
        return new Route(tier, t.Model, reason, tin, tout, Cost(t, tin, tout), Cost(Tiers[2], tin, tout));
    }

    public static decimal Cost(Tier t, int tin, int tout) => (tin * t.InPerM + tout * t.OutPerM) / 1_000_000m;

    public static string Offline(Doc d, string scrubbed)
    {
        var codes = Code.Matches(scrubbed).Select(m => m.Value).Distinct().ToList();
        var first = scrubbed.Split('.', 2)[0].Trim();
        var c = codes.Count > 0 ? " Codes: " + string.Join(", ", codes) + "." : "";
        return $"{d.Kind}: {first}.{c}";
    }

    public static (bool Valid, string Reason) Verify(string reply, string scrubbed)
    {
        if (Leaks(reply)) return (false, "reply contains an identifier pattern");
        var allowed = Code.Matches(scrubbed).Select(m => m.Value).ToHashSet();
        var bad = Code.Matches(reply).Select(m => m.Value).FirstOrDefault(c => !allowed.Contains(c));
        return bad is null ? (true, "no identifiers, every code appears in the source") : (false, $"reply invents code {bad}");
    }

    public static string Hash(string s) => Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(s)))[..12].ToLowerInvariant();

    public const string System = "You summarize a health plan document for an operations team. Identifiers are replaced by tokens like [NAME_1]; keep them as tokens. Use only codes present in the text. Two sentences at most.";

    public static async Task<Result> Process(Doc d, string engine, Func<string, string, Task<ChatReply>>? chat)
    {
        var (scrubbed, hits) = Scrub(d.Text);
        var leak = Leaks(scrubbed);
        var audit = new Audit(Hash(d.Text), "", Tokens(scrubbed), hits.Count, leak);
        if (leak)
            return new Result(d, scrubbed, hits, true, null, "blocked: an identifier survived scrubbing, nothing was sent", "blocked", audit);
        var route = Plan(d, scrubbed);
        audit = audit with { Tier = route.Tier };
        var summary = Offline(d, scrubbed);
        var source = "offline";
        if (engine == "llm" && chat is not null)
        {
            try
            {
                var r = await chat(System, scrubbed);
                var v = Verify(r.Text, scrubbed);
                if (v.Valid) { summary = r.Text; source = "llm"; }
                else { source = "offline (model reply rejected: " + v.Reason + ")"; }
            }
            catch (GatewayException e) { source = "offline (model unavailable: " + e.Message + ")"; }
        }
        return new Result(d, scrubbed, hits, false, route, summary, source, audit);
    }
}
