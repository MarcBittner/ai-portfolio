namespace ResaleDesk.Api;

public record RushRequest(int Buyers = 500, int Seats = 40, bool HoldSeats = true);

public record RushReport(int Buyers, int Seats, int TicketsIssued, int SeatsSoldTwice, int Declined, int TooLate, int DoubleClicksAbsorbed, long Milliseconds);

public static class Rush
{
    public static async Task<RushReport> Run(RushRequest req)
    {
        var buyers = Math.Clamp(req.Buyers, 1, 2000);
        var seats = Math.Clamp(req.Seats, 1, 200);
        var listings = Enumerable.Range(1, seats)
            .Select(n => Feeds.FromBoxOffice(new("101", "A", n, 9500))!)
            .ToList();
        var clock = System.Diagnostics.Stopwatch.StartNew();
        var report = req.HoldSeats ? await Held(buyers, listings) : await Unheld(buyers, listings);
        return report with { Milliseconds = clock.ElapsedMilliseconds };
    }

    static async Task<RushReport> Held(int buyers, List<Listing> listings)
    {
        var market = new Market(new(listings, []));
        var results = await Task.WhenAll(Enumerable.Range(0, buyers).Select(async i =>
        {
            await Task.Yield();
            var listing = listings[i % listings.Count];
            var scenario = i % 11 == 5 ? Scenario.CardDeclined : Scenario.Normal;
            var req = new BuyRequest(listing.Id, listing.PriceCents, $"rush-{i}", scenario);
            var first = market.Buy(req);
            var replayed = i % 7 == 0 && market.Buy(req).Replayed;
            return (first.Order.Status, replayed);
        }));

        return new(buyers, listings.Count, results.Count(r => r.Status == "confirmed"), market.Check().SeatsSoldTwice,
            results.Count(r => r.Status == "declined"), results.Count(r => r.Status == "rejected"), results.Count(r => r.replayed), 0);
    }

    // Deliberately wrong: it reads availability, waits for the card, then writes, which is the oversell the hold prevents.
    static async Task<RushReport> Unheld(int buyers, List<Listing> listings)
    {
        var sold = new System.Collections.Concurrent.ConcurrentDictionary<string, int>();
        var late = 0;
        var declined = 0;
        await Task.WhenAll(Enumerable.Range(0, buyers).Select(async i =>
        {
            var seat = listings[i % listings.Count].SeatKey;
            if (sold.ContainsKey(seat)) { Interlocked.Increment(ref late); return; }
            await Task.Delay(20);
            if (i % 11 == 5) { Interlocked.Increment(ref declined); return; }
            sold.AddOrUpdate(seat, 1, (_, n) => n + 1);
        }));

        return new(buyers, listings.Count, sold.Values.Sum(), sold.Values.Count(n => n > 1), declined, late, 0, 0);
    }
}
