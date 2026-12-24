using ShareGate.Rules;

namespace ShareGate;

/// <summary>
/// Sends what the gate let through. Before every try it asks the gate again, because consent can end
/// between the approval and the delivery.
/// </summary>
public sealed class Outbox(Store store)
{
    public static readonly int[] RetryMinutes = [5, 30, 120];
    private readonly object _one = new();

    public void Send(string visitor, Person person, Decision d)
    {
        lock (_one)
        {
            var desk = store.Desk(visitor);
            var kind = d.Partner is null ? "text" : "refer";
            var body = d.Payload.OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => $"{p.Key}={p.Value}");
            var key = Store.KeyOf([person.Id, d.Partner ?? "text", .. body]);
            var row = new Outgoing(0, key, person.Id, d.Partner, kind, d.Title, d.Payload, "waiting", 0, d.NotBefore ?? desk.Now,
                [new(desk.Now, d.Status == "approve" ? "Approved by a staff member." : "Let through by the gate.")]);
            var (saved, added) = store.Add(visitor, row);
            if (!added && saved.Status is "stopped" or "recall" or "call" or "closed")
                saved = Note(saved, desk.Now, "Sent again by a staff member.") with { Status = "waiting", Due = d.NotBefore ?? desk.Now, Tries = 0 };
            else if (!added) return;
            store.Update(saved);
            RunDue(visitor);
        }
    }

    public void Alert(string visitor, Person person, string message, string[] words)
    {
        lock (_one)
        {
            var now = store.Desk(visitor).Now;
            store.Add(visitor, new(0, Store.KeyOf(person.Id, "alert", message), person.Id, null, "alert", $"On-call worker paged for {person.Name}",
                new() { ["why"] = string.Join(", ", words) }, "delivered", 1, null, [new(now, "Paged. The page names the case, not the message.")]));
        }
    }

    /// <summary>Moves the clock to the next planned try and does everything that is due by then.</summary>
    public bool PassTime(string visitor)
    {
        lock (_one)
        {
            if (store.Outbox(visitor).Where(r => r.Due is not null).Min(r => r.Due) is not { } next) return false;
            var desk = store.Desk(visitor);
            store.Save(visitor, desk with { Now = next > desk.Now ? next : desk.Now });
            RunDue(visitor);
            return true;
        }
    }

    /// <summary>A staff member has called the partner. Closes a row that waits for that call.</summary>
    public bool Close(string visitor, long id)
    {
        lock (_one)
        {
            if (store.Outbox(visitor).FirstOrDefault(r => r.Id == id && (r.Status is "recall" or "call")) is not { } row) return false;
            store.Update(Note(row, store.Desk(visitor).Now, row.Status == "recall" ? "Staff called: the partner deleted it." : "Staff called: settled by phone.") with { Status = "closed" });
            return true;
        }
    }

    private void RunDue(string visitor)
    {
        foreach (var row in store.Outbox(visitor))
        {
            var desk = store.Desk(visitor);
            if (row.Due is { } due && due <= desk.Now) store.Update(Try(visitor, desk, row));
        }
    }

    private Outgoing Try(string visitor, Desk desk, Outgoing row)
    {
        var now = desk.Now;
        if (row.Kind == "text")
            return Note(row, now, "Text message sent.") with { Status = "delivered", Due = null, Tries = row.Tries + 1 };

        var partner = Catalog.Find(row.Partner)!;
        var allowed = Gate.Allowed(desk.People[row.PersonId], partner, now);
        if (row.Payload.Keys.Any(f => !allowed.Contains(f)))
        {
            // Nobody can tell a lost answer from a lost referral, so after a try without an answer people must ask.
            var mayBeThere = row.Status == "unsure" || row.Tries > 0;
            return Note(row, now, mayBeThere
                ? $"Not sent again: consent has ended. {partner.Name} may already have it. Call them and have it deleted."
                : "Not sent: consent has ended.") with { Status = mayBeThere ? "recall" : "stopped", Due = null };
        }
        var tries = row.Tries + 1;
        if (CallPartner(visitor, desk, row))
            return Note(row, now, $"{partner.Name} confirmed it.") with { Status = "delivered", Due = null, Tries = tries };
        if (tries > RetryMinutes.Length)
            return Note(row, now, $"No answer after {tries} tries. Call {partner.Name}.") with { Status = "call", Due = null, Tries = tries };
        var wait = RetryMinutes[tries - 1];
        return Note(row, now, $"No answer. It may or may not have arrived. Next try in {wait} minutes with the same key.")
            with { Status = "unsure", Due = now.AddMinutes(wait), Tries = tries };
    }

    /// <summary>The pretend partner. False means that no answer came back, whatever happened on the other side.</summary>
    private bool CallPartner(string visitor, Desk desk, Outgoing row)
    {
        if (desk.PartnerMode == "down") return false;
        store.Receive(visitor, row.Partner!, row.Key, row.Payload);
        if (desk.PartnerMode != "lost") return true;
        store.Save(visitor, desk with { PartnerMode = "works" });
        return false;
    }

    private static Outgoing Note(Outgoing row, DateTime at, string text) => row with { History = [.. row.History, new(at, text)] };
}
