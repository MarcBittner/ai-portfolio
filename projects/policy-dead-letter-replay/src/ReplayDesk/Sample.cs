using static ReplayDesk.CarrierAnswer;

namespace ReplayDesk;

/// <summary>
/// The sample is not a list of finished cases. It is a night on the queue: messages arrive, the carrier fails twice,
/// and the real function leaves behind whatever it leaves behind.
/// </summary>
public static class Sample
{
    private static readonly Lazy<Task<Workspace>> Night = new(Build);

    public static async Task<Workspace> Create() => (await Night.Value).Copy();

    private static async Task<Workspace> Build()
    {
        var w = new Workspace(new Broker(TimeSpan.FromHours(12)), new CarrierApi(), new Ledger());

        await Arrive(w, "2026-06-20T14:00Z", "VH-1188", 1, "NewBusiness", "2026-07-01", "9125", "CA", []);
        await Arrive(w, "2026-07-24T15:30Z", "SC-3391", 1, "NewBusiness", "2026-08-01", "21900", "GA", []);
        await Arrive(w, "2026-08-27T16:10Z", "SC-3360", 1, "NewBusiness", "2026-09-01", "10950", "TN", []);

        // Monday afternoon: the carrier first answers too late, then not at all.
        await Arrive(w, "2026-11-16T16:10Z", "HT-2041", 1, "NewBusiness", "2026-11-16", "18250", "TX", [AcceptsThenTimesOut], Refuses);
        await Arrive(w, "2026-11-16T16:12Z", "VH-1230", 1, "NewBusiness", "2026-11-16", "7300", "OR", [AcceptsThenTimesOut, AcceptsThenTimesOut], Refuses);
        await Arrive(w, "2026-11-16T16:15Z", "VH-1188", 2, "Endorsement", "2026-09-01", "12775", "CA", [], Refuses);
        await Arrive(w, "2026-11-16T16:20Z", "SC-3360", 2, "Cancellation", "2026-11-10", "0", "TN", [], Refuses);
        await Arrive(w, "2026-11-16T16:31Z", "SC-3391", 3, "Endorsement", "2026-11-15", "25550", "GA", [], Refuses);

        // The carrier is back, but what follows a lost message is not safe either.
        await Arrive(w, "2026-11-16T17:20Z", "HT-2041", 2, "Endorsement", "2026-12-01", "21900", "TX", []);
        await Arrive(w, "2026-11-16T17:40Z", "VH-1188", 3, "Endorsement", "2026-10-15", "14600", "CA", []);
        w.Broker.LoseLockOnce(Id("SC-3350", 1));
        await Arrive(w, "2026-11-16T18:05Z", "SC-3350", 1, "NewBusiness", "2026-11-16", "14600", "GA", []);

        // Tuesday morning: a short second failure, and a program that sends one policy twice.
        await Arrive(w, "2026-11-17T07:05Z", "SC-3307", 1, "NewBusiness", "2026-11-17", "29200", "NC", [], Refuses);
        await Arrive(w, "2026-11-17T07:10Z", "SC-3307", 2, "Endorsement", "2026-11-17", "32850", "NC", [], Refuses);
        await Arrive(w, "2026-11-17T07:12Z", "HT-2090", 1, "NewBusiness", "2026-11-17", "5475", "OK", [], Refuses);
        await Arrive(w, "2026-11-17T07:18Z", "HT-2090", 1, "NewBusiness", "2026-11-17", "5475", "OK", [], Refuses, "-again");
        await Arrive(w, "2026-11-17T07:45Z", "HT-2077", 1, "NewBusiness", "2026-11-17", "\"$7,300\"", "TX", []);
        await Arrive(w, "2026-11-17T07:50Z", "HT-2077", 2, "Endorsement", "2026-12-17", "10950", "TX", []);

        w.Carrier.Script([], Accepts);
        w.Broker.Now = At("2026-11-17T08:30Z");
        return w;
    }

    private static string Id(string policy, int sequence) => $"{policy}-t{sequence}";

    private static DateTimeOffset At(string time) => DateTimeOffset.Parse(time, System.Globalization.CultureInfo.InvariantCulture);

    private static async Task Arrive(Workspace w, string time, string policy, int sequence, string type, string effective, string premium, string state,
        CarrierAnswer[] next, CarrierAnswer otherwise = Accepts, string idSuffix = "")
    {
        var program = policy[..2] switch { "HT" => "Harbor Trucking", "VH" => "Vineyard Hospitality", _ => "Summit Contractors" };
        w.Broker.Now = At(time);
        w.Carrier.Script(next, otherwise);
        w.Broker.Send(Workspace.Message($$"""
            {
              "program": "{{program}}",
              "policy": "{{policy}}",
              "sequence": {{sequence}},
              "type": "{{type}}",
              "effective": "{{effective}}",
              "annualPremium": {{premium}},
              "state": "{{state}}"
            }
            """, Id(policy, sequence) + idSuffix, policy));
        await w.Deliver();
    }
}
