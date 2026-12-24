using System.Globalization;
using ReplayDesk;

namespace ReplayDeskTests;

internal static class Desk
{
    public static readonly DateTimeOffset Now = new(2026, 11, 17, 8, 30, 0, TimeSpan.Zero);
    public static readonly DateTimeOffset Early = Now.AddDays(-2);

    public static Workspace With(params StoredMessage[] dead)
    {
        var w = new Workspace(new Broker(TimeSpan.FromHours(12)) { Now = Now }, new CarrierApi(), new Ledger());
        foreach (var d in dead) w.Broker.AddDeadLetter(d);
        return w;
    }

    public static string Body(string policy, int sequence, string type, string effective, decimal premium) =>
        $$"""{"program":"Test","policy":"{{policy}}","sequence":{{sequence}},"type":"{{type}}","effective":"{{effective}}","annualPremium":{{premium.ToString(CultureInfo.InvariantCulture)}},"state":"TX"}""";

    public static StoredMessage Dead(string id, string policy, int sequence, string type, string effective, decimal premium, DateTimeOffset? enqueued = null) =>
        new(0, id, policy, enqueued ?? Early, Body(policy, sequence, type, effective, premium), new Dictionary<string, object>(), 10, "MaxDeliveryCountExceeded", "Carrier API answered 503.");

    public static void Booked(Workspace w, string policy, int sequence, string type, string effective, decimal premium, bool carrier = true)
    {
        var txn = TxnReader.Read(Body(policy, sequence, type, effective, premium)).Txn!;
        w.Ledger.Book(txn, $"{policy}-{sequence}");
        if (carrier) w.Carrier.Submit(txn);
    }
}
