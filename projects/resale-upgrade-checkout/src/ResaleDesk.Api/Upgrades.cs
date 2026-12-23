namespace ResaleDesk.Api;

public partial class Market
{
    static readonly Dictionary<string, int> Rank = new() { ["Floor"] = 0, ["Lower bowl"] = 1, ["Upper bowl"] = 2 };

    public static double TimeFactor(int hoursToShow) => hoursToShow <= 2 ? 0.75 : hoursToShow <= 24 ? 0.9 : 1.0;

    double DemandFactor(string zone)
    {
        var (total, unsold) = _primary[zone];
        return Math.Round(1 + 0.4 * (total - unsold) / total, 2);
    }

    Offer Price(Listing l, int hoursToShow)
    {
        var demand = DemandFactor(l.Zone);
        var time = TimeFactor(hoursToShow);
        var value = (long)Math.Round(l.PriceCents * demand * time / 100) * 100;
        return new(l.SeatKey, l.Zone, value, Mine.PaidCents, Math.Max(500, value - Mine.PaidCents), demand, time);
    }

    /// <summary>Offers come from whatever box-office stock is unsold in a better zone, so an event needs no upgrade setup.</summary>
    public List<Offer> Offers(int hoursToShow)
    {
        lock (_gate)
        {
            return _available.Values
                .Where(l => l.Source == Feeds.BoxOffice && Rank[l.Zone] < Rank[Mine.Zone])
                .GroupBy(l => l.Zone)
                .SelectMany(g => g.OrderBy(l => l.PriceCents).ThenBy(l => l.SeatKey).Take(2))
                .Select(l => Price(l, hoursToShow))
                .OrderBy(o => o.UpgradeCents)
                .ToList();
        }
    }

    public Result Upgrade(UpgradeRequest req)
    {
        lock (_gate)
        {
            if (_byKey.TryGetValue(req.IdempotencyKey, out var done)) return done with { Replayed = true };

            var id = NewOrderId();
            var steps = new List<Step>();
            var listing = _available.Values.FirstOrDefault(l =>
                l.SeatKey == req.SeatKey && l.Source == Feeds.BoxOffice && Rank[l.Zone] < Rank[Mine.Zone]);
            if (listing is null)
            {
                steps.Add(S("Offer is no longer available", "failed"));
                return Save(req.IdempotencyKey, new(id, "upgrade", req.SeatKey, "", 0, "rejected", "That upgrade has just gone. You keep your seat.", steps));
            }

            var offer = Price(listing, req.HoursToShow);
            Order Done(string status, string message) => new(id, "upgrade", listing.SeatKey, listing.Source, 0, status, message, steps);

            if (offer.UpgradeCents != req.ExpectedPriceCents)
            {
                steps.Add(S($"Price check: you saw {Usd(req.ExpectedPriceCents)}, it is now {Usd(offer.UpgradeCents)}", "failed"));
                return Save(req.IdempotencyKey, Done("price changed", "The upgrade price moved. Nothing was charged."), offer.UpgradeCents);
            }

            _available.Remove(listing.Id);
            _held[id] = listing;
            steps.Add(S($"Hold {listing.SeatKey}; you still own {Mine.SeatKey}"));

            if (req.Scenario == Scenario.CardDeclined)
            {
                _held.Remove(id);
                _available[listing.Id] = listing;
                _money.Add(new(id, "declined", offer.UpgradeCents));
                steps.Add(S($"Authorize {Usd(offer.UpgradeCents)}: card declined", "failed"));
                steps.Add(S($"Hold released; you keep {Mine.SeatKey}", "compensated"));
                return Save(req.IdempotencyKey, Done("declined", $"The card was declined. You still have seat {Mine.SeatKey}."));
            }

            _money.Add(new(id, "authorized", offer.UpgradeCents));
            steps.Add(S($"Authorize the difference, {Usd(offer.UpgradeCents)}"));
            var order = Capture(id, listing, "upgrade", offer.UpgradeCents, steps);

            var old = Mine;
            _sold.Remove(old.SeatKey);
            var returned = Feeds.FromBoxOffice(new(old.Section, old.Row, old.Seat, old.PaidCents))!;
            _available[returned.Id] = returned;
            Mine = new(listing.SeatKey, listing.Zone, listing.Section, listing.Row, listing.Seat, old.PaidCents + offer.UpgradeCents);
            steps.Add(S($"Return {old.SeatKey} to box-office stock"));
            return Save(req.IdempotencyKey, order with { Message = $"Upgraded to {listing.SeatKey}. {old.SeatKey} is back on sale." });
        }
    }
}
