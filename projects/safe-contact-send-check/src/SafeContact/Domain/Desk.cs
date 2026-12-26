using System.Globalization;

namespace SafeContact.Domain;

public sealed class RuleException(string message, List<string>? problems = null) : Exception(message)
{
    public List<string> Problems { get; } = problems ?? [];
}

public enum Outcome { Accepted, ReplyLost, NotAccepted }

public sealed record Reason(string Text, string? Quote = null);
public sealed record Kept(string Field, string Label, string Why);
public sealed record Verdict(string State, string Channel, string To, List<Reason> Why, Dictionary<string, string> Fields, List<Kept> Withheld);

public sealed class LimitRow
{
    public required Reading Reading { get; set; }
    public DateTime At { get; set; }
    public bool Active { get; set; } = true;
}

public sealed class Question
{
    public required string Id { get; set; }
    public required string Kind { get; set; }
    public required string Quote { get; set; }
    public string? Decision { get; set; }
}

public sealed class Item
{
    public required string Id { get; set; }
    public required string Kind { get; set; }
    public required string Receiver { get; set; }
    public required string Reference { get; set; }
    public string State { get; set; } = "queued";
    public int Attempts { get; set; }
    public DateTime? StartedUtc { get; set; }
    public DateTime? SentAt { get; set; }
    public string? SentTo { get; set; }
    public string? SentChannel { get; set; }
    public Dictionary<string, string> SentFields { get; set; } = [];
}

public sealed record Event(DateTime At, string Text);

/// <summary>One visitor's desk. Everything here is a pure rule over stored facts; sending happens outside.</summary>
public sealed class Desk
{
    public static readonly TimeSpan Lease = TimeSpan.FromSeconds(30);
    static readonly string[] Required = ["preferred_name", "need", "contact"];
    static readonly TimeSpan Open = TimeSpan.FromHours(8), Close = TimeSpan.FromHours(21);

    public required string Generation { get; set; }
    public DateTime Clock { get; set; } = Seed.Start;
    public string? Waiting { get; set; } = Seed.Waiting;
    public string? LastMessage { get; set; }
    public string ReadBy { get; set; } = "";
    public List<string> ModelRejected { get; set; } = [];
    public string Wording { get; set; } = Seed.Wording;
    public string WordingBy { get; set; } = "Our template";
    public List<string> Agreed { get; set; } = [.. Seed.AgreedAtIntake];
    public List<LimitRow> Limits { get; set; } = [];
    public List<Question> Questions { get; set; } = [];
    public List<Item> Items { get; set; } = [];
    public Dictionary<string, string>? PartnerHolds { get; set; }
    public List<Event> Events { get; set; } = [];

    public IEnumerable<Question> OpenQuestions => Questions.Where(q => q.Decision is null);
    IEnumerable<Reading> Active => Limits.Where(l => l.Active).Select(l => l.Reading);
    Reading? Find(string kind, params string[] values) => Active.FirstOrDefault(r => r.Kind == kind && (values.Length == 0 || values.Contains(r.Value)));

    public void Log(string text)
    {
        Events.Add(new(Clock, text));
        if (Events.Count > 60) Events.RemoveAt(0);
    }

    public void Receive(string text, ReadResult read)
    {
        Waiting = null;
        LastMessage = text;
        Log("Rio's message was read against the queue.");
        foreach (var r in read.Limits) Tighten(r);
        foreach (var p in read.Permissions)
        {
            if (p.Kind == "email_ok" && Find("email_off") is null) Tighten(p);
            else if (Find(p.Kind == "email_ok" ? "email_off" : "phone_off") is not null) Ask(p.Kind, p.Quote);
        }
        foreach (var d in read.Danger.Take(1)) Ask("danger", d.Quote);
        foreach (var u in read.Unread) Ask("unread", u);
        AfterTheFact();
        SyncCorrection();
    }

    void Tighten(Reading r)
    {
        if (!Active.Any(a => a.Kind == r.Kind && a.Value == r.Value)) Limits.Add(new() { Reading = r, At = Clock });
    }

    void Ask(string kind, string quote)
    {
        if (!OpenQuestions.Any(q => q.Kind == kind && (q.Quote == quote || kind != "unread")))
            Questions.Add(new() { Id = NewId(), Kind = kind, Quote = quote });
    }

    void AfterTheFact()
    {
        if (Find("phone_off") is not null && Items.Any(i => i is { Kind: "note", State: "sent", SentChannel: "text" }))
            Log("The text to Rio had already gone to this phone. It cannot be taken back. It did not say what the help is about.");
        if (Find("keep_from", "caseworker", "everyone") is not null && Items.Any(i => i is { Kind: "update", State: "sent" }))
            Log("The update had already gone to the caseworker. Rio should hear that from a person.");
    }

    public static string[] Choices(string questionKind) => questionKind switch
    {
        "danger" => ["answered"],
        "phone_ok" => ["phone_open", "nothing"],
        "email_ok" => ["email_open", "nothing"],
        _ => ["nothing", "phone_off", "email_off", "keep_from:caseworker", "keep_from:partner", "phone_open", "email_open", "hours_open", "caseworker_open", "partner_open"],
    };

    public void Decide(string id, string decision)
    {
        var q = OpenQuestions.FirstOrDefault(x => x.Id == id) ?? throw new RuleException("That question is already answered.");
        if (!Choices(q.Kind).Contains(decision)) throw new RuleException("That is not one of the choices.");
        q.Decision = decision;
        switch (decision)
        {
            case "phone_off" or "email_off": Tighten(new(decision, "", q.Quote, "a person")); break;
            case "keep_from:caseworker" or "keep_from:partner": Tighten(new("keep_from", decision.Split(':')[1], q.Quote, "a person")); break;
            case "phone_open": Lift(r => r.Kind == "phone_off"); break;
            case "email_open": Lift(r => r.Kind == "email_off"); Tighten(new("email_ok", "", q.Quote, "a person")); break;
            case "hours_open": Lift(r => r.Kind is "text_until" or "text_from"); break;
            case "caseworker_open": Lift(r => r.Kind == "keep_from" && r.Value is "caseworker" or "everyone"); break;
            case "partner_open":
                Lift(r => r.Kind == "keep_from" && r.Value is "partner" or "everyone");
                foreach (var i in Items.Where(i => i.State == "withdrawn").ToList()) i.State = "closed";
                if (!Items.Any(i => i.Kind == "referral" && i.State != "closed")) Items.Add(Seed.NewItem("referral", "partner"));
                break;
        }
        Log($"A person decided: {Seed.DecisionText(decision)}");
        AfterTheFact();
        SyncCorrection();
    }

    void Lift(Func<Reading, bool> which)
    {
        foreach (var l in Limits.Where(l => l.Active && which(l.Reading))) l.Active = false;
    }

    public void SetClock(DateTime t)
    {
        if (t < Events[^1].At) throw new RuleException($"The last thing here happened at {Day(Events[^1].At)}. Choose a later time, or the next day.");
        if (t > Seed.Start.AddDays(14)) throw new RuleException("Choose a time within 14 days.");
        Clock = t;
    }

    public void SetAgreement(IEnumerable<string> fields)
    {
        var next = fields.Distinct().ToList();
        if (next.Any(f => f is null || !Seed.Labels.ContainsKey(f))) throw new RuleException("That field does not exist.");
        Agreed = [.. Seed.Labels.Keys.Where(next.Contains)];
        Log("What Rio agreed to share with Juniper Row was changed.");
        SyncCorrection();
    }

    public void SetWording(string text, string by)
    {
        var problems = WordingCheck.Problems(text);
        if (problems.Count > 0) throw new RuleException("This wording was not used.", problems);
        Wording = text.Trim();
        WordingBy = by;
        Log($"New wording for the note to Rio, written by {by}.");
    }

    // ---- the rule, applied at the moment of sending ----

    public Verdict Judge(Item item)
    {
        if (item.Kind == "correction")
            return new("send", "partner system", "Juniper Row", [new("Juniper Row holds something that is no longer right. Nothing holds a correction back.")], Correction(), []);

        var v = item.Kind switch { "note" => Note(), "referral" => Referral(), _ => Update() };
        var holds = new List<Reason>();
        if (Waiting is not null) holds.Add(new("Rio has written since this was queued. Nobody has read it yet."));
        foreach (var q in OpenQuestions)
        {
            if (q.Kind == "danger") holds.Add(new("Rio may be in danger. A person answers first.", q.Quote));
            if (q.Kind == "unread") holds.Add(new("This sentence is about contact and the rules cannot read it.", q.Quote));
        }
        return holds.Count == 0 || v.State == "stop" ? v : v with { State = "hold", Why = [.. holds, .. v.State == "send" ? [] : v.Why] };
    }

    (TimeSpan From, TimeSpan Until) Hours()
    {
        var from = Active.Where(r => r.Kind == "text_from").Select(r => TimeSpan.Parse(r.Value, CultureInfo.InvariantCulture)).Append(Open).Max();
        var until = Active.Where(r => r.Kind == "text_until").Select(r => TimeSpan.Parse(r.Value, CultureInfo.InvariantCulture)).Append(Close).Min();
        return (from, until);
    }

    bool EmailOpen => Find("email_ok") is not null && Find("email_off") is null;

    Verdict Note()
    {
        var phone = Find("phone_off");
        if (phone is not null)
        {
            if (EmailOpen)
                return new("send", "email", Seed.Email, [new("The phone is not private.", phone.Quote), new("Rio asked for email.", Find("email_ok")!.Quote)], new() { ["message"] = Wording }, []);
            var why = new List<Reason> { new("The phone is not private.", phone.Quote) };
            why.Add(Find("email_off") is { } e ? new("Email is closed too.", e.Quote) : new("Rio has not said that email is all right. A person has to find a way."));
            return new("hold", "none", "no open way", why, [], []);
        }
        var (from, until) = Hours();
        var fields = new Dictionary<string, string> { ["message"] = Wording + WordingCheck.StopLine };
        var limits = Active.Where(r => r.Kind is "text_until" or "text_from").Select(r => new Reason("Rio set these hours.", r.Quote)).ToList();
        if (from >= until) return new("hold", "text", Seed.Phone, [new("Rio's limits leave no hour for a text. A person has to ask."), .. limits], fields, []);
        var now = Clock.TimeOfDay;
        if (now >= from && now < until)
            return new("send", "text", Seed.Phone, [new($"Texts may go from {from:hh\\:mm} to {until:hh\\:mm}, and it is {Clock:HH:mm}."), .. limits], fields, []);
        var next = Clock.Date + from + (now >= until ? TimeSpan.FromDays(1) : TimeSpan.Zero);
        return new("wait", "text", Seed.Phone, [new($"Outside the hours for texts. It can go from {Day(next)}."), .. limits], fields, []);
    }

    string? ContactLine()
    {
        if (Find("phone_off") is not null) return EmailOpen ? $"Email {Seed.Email} only. Do not call or text." : null;
        var (from, until) = Hours();
        if (from >= until) return null;
        return $"{(Find("no_calls") is null ? "Text or call" : "Text only, do not call:")} {Seed.Phone}, {from:hh\\:mm} to {until:hh\\:mm}.";
    }

    Verdict Referral()
    {
        var fields = new Dictionary<string, string>();
        var withheld = new List<Kept>();
        var line = ContactLine();
        foreach (var (key, label) in Seed.Labels)
        {
            if (Find("withhold", key) is { } w) withheld.Add(new(key, label, $"Rio wrote: \"{w.Quote}\""));
            else if (!Agreed.Contains(key)) withheld.Add(new(key, label, "Rio did not agree to share these."));
            else if (key != "contact") fields[key] = Seed.Facts[key];
            else if (line is not null) fields[key] = line;
        }
        if (Find("keep_from", "partner", "everyone") is { } k)
            return new("stop", "partner system", "Juniper Row", [new("Rio asked us not to share this.", k.Quote)], fields, withheld);
        var missing = Required.Where(r => !fields.ContainsKey(r)).Select(r => r == "contact" && Agreed.Contains(r)
            ? new Reason("There is no safe way for Juniper Row to reach Rio, so a person has to find one.")
            : new Reason($"Juniper Row cannot act without: {Seed.Labels[r]}. Rio has not agreed to share it.")).ToList();
        if (missing.Count > 0) return new("hold", "partner system", "Juniper Row", missing, fields, withheld);
        var reason = Find("phone_off") is { } p ? new Reason("Juniper Row gets the email address and is told not to call or text.", p.Quote) : new Reason("Only what Rio agreed to share.");
        return new("send", "partner system", "Juniper Row", [reason], fields, withheld);
    }

    Verdict Update()
    {
        var fields = new Dictionary<string, string> { ["preferred_name"] = Seed.Facts["preferred_name"], ["need"] = Seed.Facts["need"] };
        return Find("keep_from", "caseworker", "everyone") is { } k
            ? new("stop", "email", Seed.Caseworker, [new("Rio asked us not to tell the caseworker.", k.Quote)], fields, [])
            : new("send", "email", Seed.Caseworker, [new("Rio agreed to this at intake and has not taken it back.")], fields, []);
    }

    // ---- what the partner already holds ----

    Dictionary<string, string> Correction()
    {
        var change = new Dictionary<string, string>();
        if (PartnerHolds is null) return change;
        var want = Referral();
        var about = Items.Last(i => i.Kind == "referral").Reference;
        if (want.State == "stop") return new() { ["about"] = about, ["withdraw"] = "Take this referral back and delete it. Do not contact Rio." };
        var remove = PartnerHolds.Keys.Where(k => !want.Fields.ContainsKey(k) && !(k == "contact" && Agreed.Contains(k))).ToList();
        if (remove.Count > 0) change["remove"] = "Delete: " + string.Join(", ", remove.Select(k => Seed.Labels[k]));
        if (PartnerHolds.ContainsKey("contact") && Agreed.Contains("contact"))
        {
            var line = want.Fields.GetValueOrDefault("contact") ?? "Do not contact Rio. Wait for our next note.";
            if (PartnerHolds["contact"] != line) change["contact"] = line;
        }
        if (change.Count > 0) change["about"] = about;
        return change;
    }

    void SyncCorrection()
    {
        if (Items.Any(i => i is { Kind: "correction", State: "sending" or "unknown" })) return;
        var needed = Items.Any(i => i is { Kind: "referral", State: "sent" }) && Correction().Count > 0;
        var queued = Items.FirstOrDefault(i => i is { Kind: "correction", State: "queued" });
        if (needed && queued is null)
        {
            Items.Add(Seed.NewItem("correction", "partner"));
            Log("Juniper Row already holds something that is no longer right. A correction was queued.");
        }
        else if (!needed && queued is not null) Items.Remove(queued);
    }

    // ---- sending ----

    /// <summary>Judges and claims in one step, so whatever is claimed was cleared by the newest facts and cannot be claimed twice.</summary>
    public List<Item> Claim(DateTime utc)
    {
        var claimed = new List<Item>();
        foreach (var i in Items.Where(i => i.State == "queued"))
        {
            var v = Judge(i);
            if (v.State != "send") continue;
            (i.State, i.StartedUtc, i.SentTo, i.SentChannel, i.SentFields) = ("sending", utc, v.To, v.Channel, v.Fields);
            i.Attempts++;
            claimed.Add(i);
        }
        return claimed;
    }

    public void Finish(string id, Outcome outcome)
    {
        var i = Items.FirstOrDefault(x => x.Id == id && x.State == "sending");
        if (i is null) return;
        var name = Seed.ItemName(i.Kind);
        switch (outcome)
        {
            case Outcome.Accepted: Delivered(i); Log($"{name}: delivered."); break;
            case Outcome.ReplyLost: i.State = "unknown"; Log($"{name}: no reply came. Not known if it arrived. It is not sent again."); break;
            case Outcome.NotAccepted: i.State = "queued"; Log($"{name}: the receiver was down and took nothing. It stays in the queue."); break;
        }
        SyncCorrection();
    }

    void Delivered(Item i)
    {
        i.State = "sent";
        i.SentAt = Clock;
        if (i.Kind == "referral") PartnerHolds = new(i.SentFields);
        if (i.Kind != "correction" || PartnerHolds is null) return;
        if (i.SentFields.ContainsKey("withdraw"))
        {
            PartnerHolds = null;
            Items.Last(x => x.Kind == "referral").State = "withdrawn";
            return;
        }
        if (i.SentFields.TryGetValue("contact", out var line)) PartnerHolds["contact"] = line;
        if (i.SentFields.TryGetValue("remove", out var gone))
            foreach (var k in Seed.Labels.Where(l => gone.Contains(l.Value)).Select(l => l.Key)) PartnerHolds.Remove(k);
    }

    public void Answer(string id, bool found)
    {
        var i = Items.FirstOrDefault(x => x.Id == id && x.State == "unknown") ?? throw new RuleException("This one is no longer open.");
        if (found) { Delivered(i); Log($"{Seed.ItemName(i.Kind)}: the receiver has it, once. Nothing was sent again."); }
        else { i.State = "queued"; Log($"{Seed.ItemName(i.Kind)}: the receiver never got it. It is back in the queue and is judged again."); }
        SyncCorrection();
    }

    /// <summary>A send that was cut off by a stop of this app may have arrived, so it is treated like a lost reply.</summary>
    public void Recover(DateTime utc)
    {
        foreach (var i in Items.Where(i => i.State == "sending" && utc - i.StartedUtc > Lease))
        {
            i.State = "unknown";
            Log($"{Seed.ItemName(i.Kind)}: we were cut off while sending. Not known if it arrived.");
        }
    }

    public static string NewId() => Guid.NewGuid().ToString("N")[..12];
    public static string Day(DateTime t) => t.ToString("ddd d MMM HH:mm", CultureInfo.InvariantCulture);
}
