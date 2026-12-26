using SafeContact.Domain;

namespace SafeContact;

/// <summary>
/// Claim, send, note the result. The claim is committed before the call, so a crash in between
/// leaves a row that says "sending" and is later treated as not known, not as unsent.
/// </summary>
public sealed class Outbox(Store store)
{
    public static readonly string[] PartnerModes = ["lost", "works", "down"];

    public Desk SendCleared(string visitor, string partnerMode)
    {
        List<Item> claimed = [];
        var desk = store.Change(visitor, d => claimed = d.Claim(DateTime.UtcNow));
        foreach (var item in claimed)
        {
            var outcome = Deliver(desk.Generation, item, item.Receiver == "partner" ? partnerMode : "works");
            desk = store.Change(visitor, d => d.Finish(item.Id, outcome));
        }
        return desk;
    }

    /// <summary>The receivers are stand-ins inside this app. "lost" takes the message and then drops the reply.</summary>
    Outcome Deliver(string generation, Item item, string mode)
    {
        if (mode == "down") return Outcome.NotAccepted;
        store.Accept(generation, item);
        return mode == "lost" ? Outcome.ReplyLost : Outcome.Accepted;
    }

    public Desk Ask(string visitor, string id, string partnerMode)
    {
        var item = store.Change(visitor, _ => { }).Items.FirstOrDefault(i => i.Id == id && i.State == "unknown")
            ?? throw new RuleException("This one is no longer open.");
        if (item.Receiver == "partner" && partnerMode == "down") throw new ReceiverDownException();
        var found = store.Has(item.Receiver, item.Reference);
        return store.Change(visitor, d => d.Answer(id, found));
    }
}

public sealed class ReceiverDownException() : Exception("Juniper Row did not answer. It is still not known if the referral arrived, so nothing is sent again.");
