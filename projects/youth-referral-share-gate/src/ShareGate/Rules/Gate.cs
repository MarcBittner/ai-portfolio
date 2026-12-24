namespace ShareGate.Rules;

/// <summary>
/// Decides what may leave. The assistant proposes, this decides, and nothing here asks a model.
/// </summary>
public static class Gate
{
    public const int AdultAge = 18, QuietFrom = 21, QuietUntil = 8;

    public static Review Check(string message, Person person, Draft draft, DateTime now)
    {
        var safety = Words.Safety(message);
        var asked = Words.NeedsIn(message);
        var seen = new HashSet<string>();
        var decisions = draft.Actions.Select((a, i) => a.Tool switch
        {
            _ when safety.Stop && a.Tool != "tell_staff" => Stopped(i, a, "The message may be about danger. A person reads it before anything goes out."),
            "refer" => Refer(i, a, message, person, now, seen),
            "text_person" => Text(i, a, message, person, now),
            "tell_staff" => new Decision(i, a.Tool, "Note to staff", null, "ready", "Staff may read the whole case, so nothing is cut.",
                [], null, [], new() { ["summary"] = a.Summary ?? "" }, [], null),
            _ => Stopped(i, a, $"There is no tool called \"{a.Tool}\"."),
        }).ToList();
        var forgotten = safety.Stop ? [] : asked.Where(s => !draft.Actions.Any(a => a.Tool == "refer" && a.Partner == s)).ToArray();
        return new(safety, decisions, forgotten, safety.Stop ? SafeReply(person) : null);
    }

    /// <summary>The fields this partner may get today. Also asked again right before each delivery.</summary>
    public static HashSet<string> Allowed(Person person, Partner partner, DateTime now)
    {
        var today = DateOnly.FromDateTime(now);
        if (partner.AgreementUntil < today || !person.Consents.TryGetValue(partner.Id, out var consent) || consent.Until < today)
            return [];
        return consent.Fields.Where(partner.Needs).ToHashSet();
    }

    public static string SafeReply(Person p) =>
        $"{p.Name}, thank you for telling us. What you wrote matters, and a person from our team is reading it now. " +
        "If you are in danger right now, call 911. You can call or text 988 at any hour to talk with someone.";

    private static Decision Refer(int i, ToolCall a, string message, Person person, DateTime now, HashSet<string> seen)
    {
        if (Catalog.Find(a.Partner) is not { } partner)
            return Stopped(i, a, $"\"{a.Partner}\" is not one of our partners.");
        if (!seen.Add(partner.Id))
            return Stopped(i, a, $"The draft already has a referral to {partner.Name}.");
        var title = $"Referral to {partner.Name}";
        if (partner.AgreementUntil < DateOnly.FromDateTime(now))
            return Stopped(i, a, $"The data agreement with {partner.Name} ended on {partner.AgreementUntil:MMMM d, yyyy}. Renew it first.") with { Title = title };

        var allowed = Allowed(person, partner, now);
        var lines = new List<FieldLine>();
        var payload = new Dictionary<string, string>();
        var missing = new List<string>();
        foreach (var (field, written) in a.Fields ?? [])
        {
            var label = Catalog.Labels.GetValueOrDefault(field, field);
            var known = person.Facts.GetValueOrDefault(field);
            FieldLine Held(string why) => new(field, label, written, false, why);
            if (!partner.Needs(field)) lines.Add(Held($"{partner.Name} does not need it."));
            else if (!allowed.Contains(field)) lines.Add(Held($"{person.Name} has not agreed to share it with {partner.Name}."));
            else if (known is null && !Mentions(message, written)) lines.Add(Held("It is neither in the message nor in the record. The assistant made it up."));
            else
            {
                payload[field] = known ?? written;
                lines.Add(new(field, label, payload[field], true, known is null ? "From the message." :
                    Same(known, written) ? "Needed, and agreed." : $"The assistant wrote \"{written}\". The record is used."));
            }
        }
        foreach (var field in partner.Required.Where(f => !payload.ContainsKey(f)))
        {
            if (allowed.Contains(field) && person.Facts.TryGetValue(field, out var known))
            {
                payload[field] = known;
                lines.RemoveAll(l => l.Field == field);
                lines.Add(new(field, Catalog.Labels[field], known, true, "The assistant left it out. Added from the record."));
            }
            else missing.Add(field);
        }
        var cut = string.IsNullOrWhiteSpace(a.Note) ? null : a.Note;
        var names = string.Join(", ", missing.Select(f => Catalog.Labels[f].ToLowerInvariant()));
        var (status, reason) = missing switch
        {
            { Count: > 0 } when missing.Any(f => !allowed.Contains(f)) =>
                ("consent", $"{partner.Name} cannot help without: {names}. Ask {person.Name} first."),
            { Count: > 0 } => ("missing", $"Nobody has written down: {names}. Ask {person.Name}."),
            _ when person.Age < AdultAge => ("approve", $"{person.Name} is {person.Age}, so a staff member approves it."),
            _ => ("ready", "Only what the partner needs and the person agreed to."),
        };
        return new(i, a.Tool, title, partner.Id, status, reason, lines, cut, Words.Reveals(cut),
            status is "approve" or "ready" ? payload : [], missing.Where(f => !allowed.Contains(f)).ToArray(), null);
    }

    private static Decision Text(int i, ToolCall a, string message, Person person, DateTime now)
    {
        var body = (a.Body ?? "").Trim();
        const string title = "Text message to the person";
        if (body == "") return Stopped(i, a, "The text is empty.");
        if (Words.SaysPhoneIsRead(message))
            return new(i, a.Tool, title, null, "stopped", $"{person.Name} wrote that somebody else sees this phone. Answer in the app instead.",
                [], body, Words.Reveals(body), [], [], null);
        var reveals = Words.Reveals(body);
        var partner = Catalog.Partners.FirstOrDefault(p => body.Contains(p.Name, StringComparison.OrdinalIgnoreCase));
        var why = person.PhoneShared ? "The phone is shared, so the text says nothing about the case."
            : reveals.Length > 0 ? $"It mentions {string.Join(" and ", reveals)}. A phone screen can be read by others."
            : partner is not null ? $"It names {partner.Name}. A phone screen can be read by others."
            : Words.Promises(body) ? "It promises something that no partner has confirmed."
            : null;
        var sent = why is null ? body : $"Hi {person.Name}, there is news in the app when you have a quiet moment.";
        DateTime? wait = now.Hour >= QuietFrom ? now.Date.AddDays(1).AddHours(QuietUntil)
            : now.Hour < QuietUntil ? now.Date.AddHours(QuietUntil) : null;
        return new(i, a.Tool, title, null, wait is null ? "ready" : "wait",
            (why ?? "It gives nothing away and promises nothing.") + (wait is null ? "" : $" It waits until {QuietUntil}:00, no texts at night."),
            [], why is null ? null : body, reveals, new() { ["body"] = sent }, [], wait);
    }

    private static Decision Stopped(int i, ToolCall a, string why)
    {
        var partner = Catalog.Find(a.Partner);
        var lines = (a.Fields ?? []).Select(f => new FieldLine(f.Key, Catalog.Labels.GetValueOrDefault(f.Key, f.Key), f.Value, false, "Not sent.")).ToList();
        var text = a.Note ?? a.Body;
        return new(i, a.Tool, partner is not null ? $"Referral to {partner.Name}" : a.Tool == "text_person" ? "Text message to the person" : a.Tool,
            partner?.Id, "stopped", why, lines, text, Words.Reveals(text), [], [], null);
    }

    private static bool Same(string a, string b) => Plain(a) == Plain(b);

    private static bool Mentions(string message, string value) => Plain(value) is { Length: > 2 } v && Plain(message).Contains(v);

    /// <summary>Lower case words with one space around each, so that "2" is not found in "28".</summary>
    private static string Plain(string s)
    {
        var words = new string(s.ToLowerInvariant().Select(c => char.IsLetterOrDigit(c) ? c : ' ').ToArray())
            .Split(' ', StringSplitOptions.RemoveEmptyEntries);
        return $" {string.Join(' ', words)} ";
    }
}
