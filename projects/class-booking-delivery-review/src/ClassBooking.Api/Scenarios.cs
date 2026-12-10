namespace ClassBooking.Api;

public record ScenarioResult(string Title, string Verdict, bool Ok, IReadOnlyList<string> Log, Roster Roster);

/// Each run gets its own throwaway database, so visitors never see each other's bookings.
public static class Scenarios
{
    private static T WithStore<T>(int capacity, Func<BookingStore, T> body)
    {
        var path = Path.Combine(Path.GetTempPath(), $"class-{Guid.NewGuid():N}.db");
        try { return body(new BookingStore(path, capacity)); }
        finally
        {
            foreach (var f in new[] { path, path + "-wal", path + "-shm" }) File.Delete(f);
        }
    }

    public static ScenarioResult Retry(bool protect) => WithStore(12, store =>
    {
        var log = new List<string> { "Ana taps Book. The server saves it, but her phone loses signal before the reply." };
        for (var attempt = 1; attempt <= 4; attempt++)
        {
            var r = store.Reserve("Ana", protect ? "tap-7f3a" : null);
            log.Add($"Request {attempt}: reservation #{r.Id} {r.Status}{(r.Replayed ? " (replayed, nothing new written)" : "")}");
        }
        var roster = store.Roster();
        var ok = roster.Confirmed == 1;
        return new ScenarioResult("A lost reply and three retries",
            ok ? "Ana holds 1 seat." : $"Ana holds {roster.Confirmed} seats and would be charged {roster.Confirmed} times.",
            ok, log, roster);
    });

    public static ScenarioResult Rush() => WithStore(12, store =>
    {
        var results = new Reservation[40];
        Parallel.For(0, 40, new ParallelOptions { MaxDegreeOfParallelism = 8 },
            i => results[i] = store.Reserve($"Member {i + 1}", $"rush-{i}"));
        var roster = store.Roster();
        var ok = roster.Confirmed == 12 && roster.Waitlisted == 28;
        return new ScenarioResult("40 members, 12 spots, all at once",
            $"{roster.Confirmed} confirmed, {roster.Waitlisted} waitlisted. " + (ok ? "No overbooking." : "Overbooked."),
            ok, [$"{results.Length} requests sent on 8 parallel workers."], roster);
    });

    public static ScenarioResult Cancel() => WithStore(2, store =>
    {
        var ana = store.Reserve("Ana", "a");
        store.Reserve("Ben", "b");
        var chi = store.Reserve("Chi", "c");
        var promoted = store.Cancel(ana.Id);
        return new ScenarioResult("A cancellation in a full class",
            $"{promoted} moved from the waitlist into Ana's spot.", promoted == "Chi",
            [$"Class holds 2. Ana and Ben are confirmed; Chi is {chi.Status}.", "Ana cancels."], store.Roster());
    });
}
