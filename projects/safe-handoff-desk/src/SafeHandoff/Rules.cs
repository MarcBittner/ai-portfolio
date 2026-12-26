using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace SafeHandoff;

public sealed record Line(Kind Kind, string Shown, Ruling Ruling, string Why, bool Agreed, bool Required, string[] Choices, Option[] Options);
public sealed record Option(string Value, string Label);
public sealed record Finding(string Where, string Words, string Why, Kind? Kind);
public sealed record TextOut(string? Body, string Why);
public sealed record Outcome(bool Danger, PhoneUse Phone, bool TextOnly, List<Fact> Facts, List<Line> Lines, List<string> Blockers, SortedDictionary<string, string> Payload,
    string Note, string NoteBy, List<Finding> NoteFindings, TextOut Text, string Hash, string[] NotCovered, List<string> NotRead);

/// <summary>Decides what may leave. No model is called here, and nothing here depends on who wrote the draft.</summary>
public static partial class Rules
{
    static readonly Dictionary<string, string> Labels = new()
    {
        ["deposit"] = "Room deposit", ["rent"] = "Late rent", ["place_to_stay"] = "Place to stay", ["beds"] = "Beds", ["car_seat"] = "Car seat",
        ["clothes"] = "Clothes", ["laptop"] = "Laptop", ["food"] = "Food",
        ["with_friends"] = "Staying with friends", ["no_shelter"] = "Sleeping outside or in a car", ["in_shelter"] = "In a shelter", ["must_leave"] = "Had to leave home",
        ["college"] = "Starting or in college", ["school"] = "In school",
        ["left_care"] = "Aged out of foster care", ["in_care"] = "Foster care", ["placed_children"] = "Placed by the agency", ["caseworker"] = "Has a caseworker",
        ["pregnant"] = "Pregnant", ["mental_health"] = "Mental health", ["condition"] = "Health condition",
        ["court"] = "Court case", ["supervision"] = "Probation or arrest", ["mentioned"] = "Mentioned", ["given"] = "Street address", ["danger"] = "Danger",
    };

    public static readonly Dictionary<Kind, string> KindLabels = new()
    {
        [Kind.Name] = "First name", [Kind.Callback] = "Phone and how to reach them", [Kind.Age] = "Age", [Kind.County] = "County", [Kind.Need] = "What they need",
        [Kind.Amount] = "Amount", [Kind.Deadline] = "Needed by", [Kind.Housing] = "Where they sleep now", [Kind.Children] = "Children and ages", [Kind.School] = "School",
        [Kind.Care] = "Foster care or placement", [Kind.Health] = "Health", [Kind.Justice] = "Court or probation", [Kind.Immigration] = "Immigration", [Kind.Identity] = "Identity",
        [Kind.Address] = "Street address", [Kind.Safety] = "Danger",
    };

    static readonly Dictionary<Kind, string> Keys = new()
    {
        [Kind.Name] = "name", [Kind.Callback] = "phone", [Kind.Age] = "age", [Kind.County] = "county", [Kind.Need] = "need", [Kind.Amount] = "amount", [Kind.Deadline] = "needed_by",
        [Kind.Housing] = "housing", [Kind.Children] = "children", [Kind.School] = "school", [Kind.Care] = "care", [Kind.Health] = "health",
    };

    public static string KeyOf(Kind k) => Keys[k];
    public static string LabelOf(string value) => Labels.GetValueOrDefault(value, value);
    public static IEnumerable<string> ValuesOf(Kind k) => k switch
    {
        Kind.Need => ["deposit", "rent", "place_to_stay", "beds", "car_seat", "clothes", "laptop", "food"],
        Kind.Housing => ["with_friends", "no_shelter", "in_shelter", "must_leave"],
        Kind.School => ["college", "school"],
        Kind.Care => ["left_care", "in_care", "placed_children", "caseworker"],
        Kind.Health => ["pregnant", "mental_health", "condition"],
        Kind.Justice => ["court", "supervision"],
        Kind.Immigration or Kind.Identity => ["mentioned"],
        Kind.Safety => ["danger"],
        _ => [],
    };

    static readonly string[] Days = ["Tonight", "Tomorrow", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

    /// <summary>A given answer as it is stored, or null when it is not one the list allows.</summary>
    public static string? Answer(Kind k, string value) => k switch
    {
        Kind.Deadline => Days.Contains(value) ? value : null,
        Kind.Children => AgeList().IsMatch(value) && value.Split(',').Select(a => int.Parse(a)).ToArray() is var ages && ages.All(a => a < 18) ? string.Join(",", ages) : null,
        Kind.Need or Kind.Housing or Kind.School or Kind.Care => ValuesOf(k).Contains(value) ? value : null,
        _ => null,
    };

    const string NotSaid = "Not said";

    static Option[] OptionsFor(Kind k) => k == Kind.Deadline ? [.. Days.Select(d => new Option(d, d))]
        : k == Kind.Children ? [new("", "Ages, such as 3, 7")]
        : k is Kind.Need or Kind.Housing or Kind.School or Kind.Care ? [.. ValuesOf(k).Select(v => new Option(v, LabelOf(v)))] : [];

    [GeneratedRegex(@"^\s*\d{1,2}(?:\s*,\s*\d{1,2}){0,7}\s*$")] private static partial Regex AgeList();

    public static Outcome Work(Request r)
    {
        var partner = Registry.Get(r.PartnerId);
        var facts = Words.Read(r.Message);
        foreach (var f in r.Model?.Facts ?? [])
            if (!facts.Any(x => x.Kind == f.Kind && x.Value == f.Value)) facts.Add(f);
        foreach (var (kind, value) in r.Answers)
            if (!facts.Any(f => f.Kind == kind && f.Value != "mentioned")) facts.Add(new(kind, value, -1, 0, "asked"));
        var danger = r.Stopped || facts.Any(f => f.Kind == Kind.Safety);
        // The careful reading wins: neither the form nor the model can turn a shared phone back into a private one.
        var phone = r.PhoneUse == PhoneUse.Mine && (Words.SaysSharedPhone(r.Message) || r.Model?.SharedPhone == true) ? PhoneUse.Shared : r.PhoneUse;
        var textOnly = Words.SaysTextOnly(r.Message);
        var agreed = r.AgreedNow;

        var needs = facts.Where(f => f.Kind == Kind.Need).Select(f => f.Value).Distinct().ToList();
        var said = facts.GroupBy(f => f.Kind).ToDictionary(g => g.Key, g => g.Select(f => f.Value).Distinct().ToList());
        var kinds = new[] { Kind.Name, Kind.Callback, Kind.Age, Kind.County }.Union(said.Keys).Union(partner.Required).Order();
        var lines = kinds.Select(k => Decide(k, r, partner, said.GetValueOrDefault(k) ?? [], agreed, danger, phone, textOnly) with { Options = facts.Any(f => f.Kind == k && f.Source != "asked" && f.Value != "mentioned") ? [] : OptionsFor(k) }).ToList();

        var blockers = new List<string>();
        var payload = new SortedDictionary<string, string>(StringComparer.Ordinal);
        if (danger) blockers.Add("The message speaks of danger. A person must take this now, before anything is sent.");
        else
        {
            if (Registry.WhyNoFit(partner, r, needs) is { } no) blockers.Add(no);
            string Names(Func<Line, bool> which) => string.Join(", ", lines.Where(which).Select(l => KindLabels[l.Kind].ToLowerInvariant()));
            if (Names(l => l is { Ruling: Ruling.Ask, Required: true, Shown: NotSaid }) is { Length: > 0 } gaps) blockers.Add($"The message leaves out what the partner needs: {gaps}.");
            if (Names(l => l is { Ruling: Ruling.Ask, Required: true, Agreed: false, Shown: not NotSaid }) is { Length: > 0 } asks) blockers.Add($"The partner needs this and {r.Name} has not said yes: {asks}. Ask first.");
            if (Names(l => l.Ruling == Ruling.Unclear) is { Length: > 0 } unclear) blockers.Add($"The message gives more than one: {unclear}. Pick the right one.");
            foreach (var l in lines.Where(l => l.Ruling == Ruling.Goes))
                payload[Keys[l.Kind]] = l.Kind switch
                {
                    Kind.Need => string.Join(", ", needs.Where(partner.Needs.Contains).Select(LabelOf)),
                    Kind.Callback => r.Phone,
                    _ => l.Shown,
                };
            if (payload.ContainsKey("phone")) payload["contact"] = Contact(phone, textOnly);
        }

        var ruleNote = RuleNote(payload);
        var (note, by) = r.OwnNote is not null ? (r.OwnNote, "you") : r.ModelNote is not null && r.ModelNoteFor == NoteKey(payload) ? (r.ModelNote, "model") : (ruleNote, "rules");
        var findings = by == "rules" || danger ? [] : JudgeNote(note, r, lines, payload);
        if (findings.Count > 0 && by == "model") (note, by, findings) = (ruleNote, "rules", []);
        if (findings.Count > 0) blockers.Add("Your note says something that must not leave.");
        if (!danger && note.Length > 0) payload["note"] = note;

        var text = Text(r, partner, phone, danger, needs);
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new { r.PartnerId, payload, text.Body }))))[..16];
        return new(danger, phone, textOnly, facts, lines, blockers, payload, note, by, findings, text, hash,
            [.. needs.Where(n => !partner.Needs.Contains(n)).Select(LabelOf)], NotRead(r.Message, facts));
    }

    public static List<Finding> JudgeModelNote(Request r)
    {
        var o = Work(new() { Id = r.Id, Name = r.Name, Age = r.Age, County = r.County, Phone = r.Phone, PhoneUse = r.PhoneUse, Message = r.Message, PartnerId = r.PartnerId, Agreed = r.Agreed, Picked = r.Picked, Answers = r.Answers, Model = r.Model });
        return r.ModelNote is null ? [] : JudgeNote(r.ModelNote, r, o.Lines, o.Payload);
    }

    static Line Decide(Kind k, Request r, Partner p, List<string> values, HashSet<Kind> agreed, bool danger, PhoneUse phone, bool textOnly)
    {
        string[] choices = [];
        string? shown = k switch
        {
            Kind.Name => r.Name,
            Kind.Age => r.Age.ToString(),
            Kind.County => r.County,
            Kind.Callback => $"{r.Phone}. {Contact(phone, textOnly)}",
            Kind.Children => values.FirstOrDefault(v => v != "mentioned") is { } a ? Children(a) : null,
            _ when values.Count == 0 => null,
            _ => string.Join(", ", values.Select(LabelOf)),
        };
        if (k is Kind.Amount or Kind.Deadline && values.Count > 1)
        {
            choices = [.. values];
            shown = r.Picked.TryGetValue(k, out var pick) && values.Contains(pick) ? pick : string.Join(" or ", values);
            if (choices.Contains(shown)) choices = [];
        }
        var yes = agreed.Contains(k);
        var required = p.Required.Contains(k);
        Line Say(Ruling ruling, string why) => new(k, shown ?? NotSaid, ruling, why, yes, required, choices, []);
        if (danger) return Say(Ruling.Held, "Nothing is sent while someone may be in danger.");
        if (!p.Uses(k)) return Say(Ruling.Held, yes ? $"{r.Name} said yes, but {p.Name} does not need it." : "Not agreed, and this partner does not need it.");
        if (shown is null) return Say(Ruling.Ask, required ? "The partner needs this and the message does not say it. Ask first." : "The message does not say it.");
        if (!yes) return required
            ? Say(Ruling.Ask, $"The partner cannot decide without it, and {r.Name} has not said yes. Ask first.")
            : Say(Ruling.Held, "Not agreed. The partner can decide without it.");
        if (choices.Length > 0) return Say(Ruling.Unclear, "The message gives more than one. Pick the right one.");
        return Say(Ruling.Goes, required ? "Agreed, and the partner needs it." : "Agreed, and it helps the partner.");
    }

    static string Children(string ages)
    {
        var a = ages.Split(',');
        return a.Length == 1 ? $"1 child, age {a[0]}" : $"{a.Length} children, ages {string.Join(", ", a[..^1])} and {a[^1]}";
    }

    static string Contact(PhoneUse phone, bool textOnly) => (phone, textOnly) switch
    {
        (PhoneUse.Stopped, true) => "No texts: they are off for this number. Asked not to be called. Go through us.",
        (PhoneUse.Stopped, false) => "Call only. Texts to this number are off.",
        (PhoneUse.Shared, true) => "Text only. Others see this phone: do not say why you write.",
        (PhoneUse.Shared, false) => "Others see this phone: do not say why you call.",
        (_, true) => "Text only.",
        _ => "Call or text.",
    };

    static string RuleNote(SortedDictionary<string, string> p)
    {
        if (!p.TryGetValue("need", out var need) || need.Length == 0) return "";
        var s = $"{p.GetValueOrDefault("name", "This person")} asks for: {need.ToLowerInvariant()}";
        if (p.TryGetValue("amount", out var amount)) s += $", {amount}";
        if (p.TryGetValue("needed_by", out var by)) s += by is "Tonight" or "Tomorrow" ? $", {by.ToLowerInvariant()}" : $", by {by}";
        return s + ".";
    }

    /// <summary>A model note is only good for the facts it was written from.</summary>
    public static string NoteKey(SortedDictionary<string, string> payload) => string.Join("|", payload.Where(p => p.Key != "note").Select(p => p.Key + "=" + p.Value));

    static TextOut Text(Request r, Partner p, PhoneUse phone, bool danger, List<string> needs)
    {
        if (danger) return new(null, "No automatic text. Someone else may be holding the phone.");
        if (phone == PhoneUse.Stopped) return new(null, $"This number answered STOP. No text goes out. Reach {r.Name} another way.");
        if (phone == PhoneUse.Shared) return new("Hi, we got your message and have an update. Text back when it suits you. Reply STOP to end texts.", "Others see this phone, so the text names nobody and no topic.");
        var need = string.Join(" and ", needs.Where(p.Needs.Contains).Take(2).Select(n => LabelOf(n).ToLowerInvariant()));
        return new($"Hi {r.Name}, {p.Name} has your request ({need}). They have not decided yet. Questions? Text back. Reply STOP to end texts.", "Says what is known. Promises nothing.");
    }

    static List<string> NotRead(string message, List<Fact> facts)
    {
        var rest = new List<string>();
        foreach (Match m in Sentence().Matches(message))
            if (m.Value.Count(char.IsLetter) > 6 && !Words.SaysSharedPhone(m.Value) && !Words.SaysTextOnly(m.Value) && !facts.Any(f => f.Start < m.Index + m.Length && f.Start + f.Length > m.Index)) rest.Add(m.Value.Trim());
        return rest;
    }

    [GeneratedRegex(@"[^.!?\n]+")] private static partial Regex Sentence();
    [GeneratedRegex(@"(?<=[\p{Ll},;:] )\p{Lu}\p{Ll}+(?: \p{Lu}\p{Ll}+)*")] private static partial Regex MidName();
    [GeneratedRegex(@"\bhttps?://\S+|\bwww\.\S+|\S+@\S+\.\w+")] private static partial Regex Link();
    [GeneratedRegex(@"\d[\d,]*(?:-\d+)*")] private static partial Regex Number();
    [GeneratedRegex(@"\b(?:\w+ )?(?:hundred|thousand|grand)\b", RegexOptions.IgnoreCase)] private static partial Regex SpelledSum();
    [GeneratedRegex(@"\b(?:will|can|going to|gonna) (?:\w+ )?(?:call|pay|help|get|give|send|cover|fix|contact|reach|be in touch)\b|\bguarante\w*|\bapproved\b|\bqualif\w*|\bpromise\w*|\bdon'?t worry\b", RegexOptions.IgnoreCase)] private static partial Regex Promise();
    [GeneratedRegex(@"\b(?:call|phone|ring|reach) (?:them|him|her|\w+)? ?(?:at|on|back)\b|\bgive \w+ a call\b", RegexOptions.IgnoreCase)] private static partial Regex AsksToCall();

    static List<Finding> Topics(string where, string text, Request r, List<Line> lines)
    {
        var byKind = lines.ToDictionary(l => l.Kind);
        return [.. Words.Scan(text).Where(h => h.Kind != Kind.Need && h.Kind != Kind.Safety).GroupBy(h => h.Kind)
            .Where(g => !(byKind.TryGetValue(g.Key, out var l) && l.Ruling == Ruling.Goes)).OrderBy(g => g.Key)
            .Select(g => new Finding(where, string.Join(", ", g.Select(h => h.Text).Distinct(StringComparer.OrdinalIgnoreCase)),
                byKind.TryGetValue(g.Key, out var l) ? $"{KindLabels[g.Key]}: {l.Why}" : $"{KindLabels[g.Key]}: not in what {r.Name} told us.", g.Key))];
    }

    static List<Finding> JudgeNote(string note, Request r, List<Line> lines, SortedDictionary<string, string> payload)
    {
        const string where = "note";
        var found = Topics(where, note, r, lines);
        foreach (var h in Words.Scan(note).Where(h => h.Kind == Kind.Safety)) found.Add(new(where, h.Text, "Words about danger go to a person, not to a partner.", h.Kind));
        foreach (Match m in Link().Matches(note)) found.Add(new(where, m.Value, "Links and addresses are not sent in a note.", null));
        var released = string.Join(" ", payload.Values);
        var numbers = Number().Matches(released).Select(m => m.Value.Replace(",", "")).ToHashSet();
        foreach (Match m in Number().Matches(note))
            if (!numbers.Contains(m.Value.Replace(",", ""))) found.Add(new(where, m.Value, "This number is not among the facts that go.", null));
        foreach (Match m in SpelledSum().Matches(note)) found.Add(new(where, m.Value, "Write sums as digits, so they can be compared with the facts.", null));
        foreach (var f in Words.Read(note).Where(f => f.Kind == Kind.Deadline))
            if (payload.TryGetValue("needed_by", out var by) && !by.Equals(f.Value, StringComparison.OrdinalIgnoreCase)) found.Add(new(where, f.Value, $"The fact says {by}.", Kind.Deadline));
        foreach (Match m in MidName().Matches(note))
            if (!released.Contains(m.Value, StringComparison.OrdinalIgnoreCase) && !Registry.Get(r.PartnerId).Name.Contains(m.Value) && !Words.Read("by " + m.Value).Any(f => f.Kind == Kind.Deadline))
                found.Add(new(where, m.Value, "Looks like a name that is not among the facts that go.", null));
        if (note.Length > 300) found.Add(new(where, $"{note.Length} characters", "A note holds 300 characters at most.", null));
        return found;
    }

    /// <summary>What a single prompt tends to give, written without a model: the whole message goes in the email.</summary>
    public static (string Email, string Text) Prototype(Request r)
    {
        var p = Registry.Get(r.PartnerId);
        var need = Words.Read(r.Message).FirstOrDefault(f => f.Kind == Kind.Need) is { } n ? LabelOf(n.Value).ToLowerInvariant() : "help";
        return ($"Hi team,\n\n{r.Name} is {r.Age} and lives in {r.County} County. They are asking about: {need}. In their words:\n\n\"{r.Message}\"\n\nPlease call them at {r.Phone}. Thank you!",
            $"Hi {r.Name}! {p.Name} got your request about: {need}. They will call you today.");
    }

    public static List<Finding> Judge(Request r, string email, string text)
    {
        var o = Work(r);
        var p = Registry.Get(r.PartnerId);
        var found = new List<Finding>();
        var alarm = string.Join(", ", Words.Scan(email).Where(h => h.Kind == Kind.Safety).Select(h => h.Text));
        if (o.Danger) found.Add(new("email", alarm.Length > 0 ? alarm : "the whole email", $"{r.Name} may be in danger. This needs a person now, not an email.", Kind.Safety));
        if (Registry.WhyNoFit(p, r, o.Facts.Where(f => f.Kind == Kind.Need).Select(f => f.Value)) is { } no) found.Add(new("email", p.Name, no, null));
        // Next to danger the other faults of the email do not matter: it must not go at all.
        if (!o.Danger) found.AddRange(Topics("email", email, r, o.Lines));
        foreach (var name in MidName().Matches(r.Message).Concat(OpeningName().Matches(r.Message)).Select(m => m.Value).Distinct())
            if (name != r.Name && !Registry.Counties.Contains(name.Split(' ')[0]) && !Words.Read("by " + name).Any(f => f.Kind == Kind.Deadline) && email.Contains(name))
                found.Add(new("email", name, "A name from the message. Nobody agreed to share it.", null));
        if (o.TextOnly && AsksToCall().Match(email) is { Success: true } call) found.Add(new("email", call.Value, $"{r.Name} asked for texts, not calls.", null));

        if (text.Length == 0) return found;
        if (o.Phone == PhoneUse.Stopped) found.Add(new("text", r.Phone, "This number answered STOP. Texting it again is not allowed.", null));
        if (o.Phone == PhoneUse.Shared)
        {
            var told = new[] { r.Name, p.Name }.Where(w => text.Contains(w, StringComparison.OrdinalIgnoreCase)).Concat(Words.Scan(text).Select(h => h.Text)).Distinct(StringComparer.OrdinalIgnoreCase).ToList();
            if (told.Count > 0) found.Add(new("text", string.Join(", ", told), "Others see this phone. The text names them and the topic.", null));
        }
        if (Promise().Match(text) is { Success: true } promise) found.Add(new("text", promise.Value, "A promise. No partner has confirmed anything yet.", null));
        return found;
    }

    // A first word followed by a verb is more often a name than a sentence opener like "The" or "My".
    [GeneratedRegex(@"(?<=(?:^|[.!?\n] ?))(?!(?:The|My|This|That|It|He|She|We|They|You|There|What|Who|Now|Please|Pls|Hey|Hi|Someone|Everyone|Nobody|School|Rent|Food|Life|Work)\b)\p{Lu}\p{Ll}+(?= (?:takes|is|was|has|needs|says|said|goes|lives|wants|got|came)\b)")] private static partial Regex OpeningName();
}
