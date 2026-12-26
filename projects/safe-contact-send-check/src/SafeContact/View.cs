using System.Globalization;
using SafeContact.Domain;

namespace SafeContact;

public static class View
{
    static readonly Dictionary<string, string> Channels = new() { ["text"] = "Text", ["email"] = "Email", ["none"] = "Nowhere", ["partner system"] = "Referral" };

    public static object Of(Desk d, List<Received> received)
    {
        var before = Seed.NewDesk();
        before.Waiting = null;
        return new
        {
            clock = d.Clock.ToString("yyyy-MM-ddTHH:mm", CultureInfo.InvariantCulture),
            clockText = Desk.Day(d.Clock),
            waiting = d.Waiting,
            lastMessage = d.LastMessage,
            readBy = d.ReadBy,
            modelRejected = d.ModelRejected,
            wording = d.Wording,
            wordingBy = d.WordingBy,
            limits = d.Limits.Select(l => new { text = LimitText(l.Reading), l.Reading.Quote, l.Reading.Source, l.Active }),
            questions = d.OpenQuestions.Select(q => new { q.Id, q.Kind, q.Quote, choices = Desk.Choices(q.Kind).Select(c => new { id = c, text = Seed.DecisionText(c) }) }),
            agreement = Seed.Labels.Select(l => new { field = l.Key, label = l.Value, agreed = d.Agreed.Contains(l.Key) }),
            items = d.Items.Where(i => i.State != "closed").Select(i => ItemOf(d, i, before.Items.FirstOrDefault(b => b.Kind == i.Kind) is { } b ? before.Judge(b) : null)),
            ready = d.Items.Count(i => i.State == "queued" && d.Judge(i).State == "send"),
            received = received.Select(r => new { r.Receiver, r.Reference, r.Kind, channel = Channels[r.Channel], to = r.SentTo, r.Times, fields = Fields(r.Fields) }),
            events = d.Events.AsEnumerable().Reverse().Select(e => new { at = Desk.Day(e.At), e.Text }),
        };
    }

    static object ItemOf(Desk d, Item i, Verdict? before)
    {
        var gone = i.State != "queued";
        var v = d.Judge(i);
        var (channel, to, fields) = gone ? (i.SentChannel!, i.SentTo!, i.SentFields) : (v.Channel, v.To, v.Fields);
        var was = before is null || gone ? null : Difference(before, v);
        return new
        {
            i.Id, i.Kind, name = Seed.ItemName(i.Kind), i.Reference, i.Attempts,
            state = gone ? i.State : v.State,
            channel = Channels[channel], to,
            why = gone ? [] : v.Why,
            was,
            fields = Fields(fields),
            withheld = i.Kind == "referral" ? v.Withheld : [],
            sentAt = i.SentAt is { } t ? Desk.Day(t) : null,
        };
    }

    /// <summary>What would have gone out on the facts known when the item was queued, if that is different now.</summary>
    static string? Difference(Verdict before, Verdict now)
    {
        if (now.State == "send" && before.To == now.To && before.Fields.GetValueOrDefault("contact") == now.Fields.GetValueOrDefault("contact") && before.Fields.Keys.ToHashSet().SetEquals(now.Fields.Keys)) return null;
        return before.Fields.TryGetValue("contact", out var line) ? $"Cleared to go to Juniper Row with: {line}" : $"Cleared to go as {Channels[before.Channel].ToLowerInvariant()} to {before.To}.";
    }

    static IEnumerable<object> Fields(Dictionary<string, string> fields) => fields.Select(f => new { key = f.Key, label = Label(f.Key), value = f.Value });

    static string Label(string key) => key switch
    {
        "message" => "Message", "remove" => "Take out", "withdraw" => "Withdraw", "about" => "About referral",
        _ => Seed.Labels.GetValueOrDefault(key, key),
    };

    static string LimitText(Reading r) => r.Kind switch
    {
        "phone_off" => "No texts or calls to this phone",
        "email_off" => "No email",
        "email_ok" => "Email is all right",
        "no_calls" => "No calls",
        "text_until" => $"No texts from {r.Value}",
        "text_from" => $"No texts before {r.Value}",
        "withhold" => $"Do not share: {Seed.Labels[r.Value].ToLowerInvariant()}",
        _ => r.Value switch
        {
            "caseworker" => "Do not tell the caseworker",
            "partner" => "Do not share with Juniper Row",
            "caregiver" => "Do not tell the family at home (nothing is queued to them)",
            _ => "Do not tell anyone",
        },
    };
}
