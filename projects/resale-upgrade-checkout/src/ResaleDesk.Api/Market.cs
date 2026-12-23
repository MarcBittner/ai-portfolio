namespace ResaleDesk.Api;

public enum Scenario { Normal, SoldElsewhere, PriceChanged, CardDeclined, ConfirmTimeoutBooked, ConfirmTimeoutNotBooked }

public record Step(string At, string Text, string Outcome);

public record Order(string Id, string Kind, string SeatKey, string Source, long ChargeCents, string Status, string Message, List<Step> Steps);

public record Ticket(string SeatKey, string Zone, string Section, string Row, int Seat, long PaidCents);

public record Money(string OrderId, string Action, long Cents);

public record BuyRequest(string ListingId, long ExpectedPriceCents, string IdempotencyKey, Scenario Scenario = Scenario.Normal);

public record UpgradeRequest(string SeatKey, long ExpectedPriceCents, string IdempotencyKey, int HoursToShow, Scenario Scenario = Scenario.Normal);

public record Offer(string SeatKey, string Zone, long CurrentValueCents, long CreditCents, long UpgradeCents, double DemandFactor, double TimeFactor);

public record Checks(int SeatsSoldTwice, long CapturedWithoutSeatCents, int OpenHolds, int AwaitingReconcile);

public record Result(Order Order, bool Replayed, long? NewPriceCents = null);

public partial class Market
{
    readonly object _gate = new();
    readonly Dictionary<string, Listing> _available;
    readonly Dictionary<string, string> _sold = new();
    readonly Dictionary<string, Listing> _held = new();
    readonly Dictionary<string, Result> _byKey = new();
    readonly Dictionary<string, (Listing Listing, bool PartnerBooked, string Key)> _pending = new();
    readonly List<Order> _orders = [];
    readonly List<Money> _money = [];
    readonly Dictionary<string, (int Total, int Unsold)> _primary;
    int _next = 1000;

    public IReadOnlyList<Rejected> Rejected { get; }
    public Ticket Mine { get; private set; }

    public Market(Intake intake)
    {
        _available = intake.Listings.ToDictionary(l => l.Id);
        Rejected = intake.Rejected;
        Mine = new Ticket("226-K-12", "Upper bowl", "226", "K", 12, 4500);
        _sold[Mine.SeatKey] = "your ticket";
        _primary = new() { ["Floor"] = (40, 6), ["Lower bowl"] = (400, 90), ["Upper bowl"] = (600, 330) };
    }

    public List<Listing> Available()
    {
        lock (_gate) return _available.Values.OrderBy(l => l.PriceCents).ThenBy(l => l.SeatKey).ToList();
    }

    public List<Order> Orders()
    {
        lock (_gate) return Enumerable.Reverse(_orders).ToList();
    }

    public List<Money> Ledger()
    {
        lock (_gate) return _money.ToList();
    }

    public Checks Check()
    {
        lock (_gate)
        {
            var confirmed = _orders.Where(o => o.Status == "confirmed").ToList();
            var twice = confirmed.GroupBy(o => o.SeatKey).Count(g => g.Count() > 1);
            var orphan = _money.Where(m => m.Action == "captured" && confirmed.All(o => o.Id != m.OrderId)).Sum(m => m.Cents);
            return new(twice, orphan, _held.Count, _pending.Count);
        }
    }

    static Step S(string text, string outcome = "ok") => new(DateTime.UtcNow.ToString("HH:mm:ss.fff"), text, outcome);

    static string Usd(long cents) => $"${cents / 100m:0.00}";

    string NewOrderId() => $"ORD-{++_next}";

    Result Save(string key, Order order, long? newPrice = null)
    {
        var at = _orders.FindIndex(o => o.Id == order.Id);
        if (at < 0) _orders.Add(order);
        else _orders[at] = order;
        return _byKey[key] = new Result(order, false, newPrice);
    }

    public Result Buy(BuyRequest req)
    {
        lock (_gate)
        {
            if (_byKey.TryGetValue(req.IdempotencyKey, out var done)) return done with { Replayed = true };

            var id = NewOrderId();
            var steps = new List<Step>();
            if (!_available.TryGetValue(req.ListingId, out var listing))
            {
                steps.Add(S("Seat is no longer available", "failed"));
                return Save(req.IdempotencyKey, new(id, "purchase", "", "", 0, "rejected", "That seat has just gone.", steps));
            }

            Order Done(string status, string message, long charge = 0) =>
                new(id, "purchase", listing.SeatKey, listing.Source, charge, status, message, steps);

            if (req.Scenario == Scenario.SoldElsewhere)
            {
                _available.Remove(listing.Id);
                steps.Add(S($"Hold seat {listing.SeatKey} at {listing.Source}: already sold there", "failed"));
                steps.Add(S("Listing removed; no money touched", "compensated"));
                var near = _available.Values.Where(l => l.Zone == listing.Zone).OrderBy(l => Math.Abs(l.PriceCents - listing.PriceCents)).FirstOrDefault();
                var hint = near is null ? "No similar seat is left." : $"Closest match: {near.SeatKey} at {Usd(near.PriceCents)}.";
                return Save(req.IdempotencyKey, Done("rejected", $"Sold on another marketplace. {hint}"));
            }

            if (req.Scenario == Scenario.PriceChanged)
            {
                listing = _available[listing.Id] = listing with { PriceCents = listing.PriceCents + listing.PriceCents * 8 / 100 };
            }

            if (listing.PriceCents != req.ExpectedPriceCents)
            {
                steps.Add(S($"Price check: you saw {Usd(req.ExpectedPriceCents)}, source now says {Usd(listing.PriceCents)}", "failed"));
                return Save(req.IdempotencyKey, Done("price changed", "The price moved. Nothing was charged; buy again to accept the new price."), listing.PriceCents);
            }

            _available.Remove(listing.Id);
            _held[id] = listing;
            steps.Add(S($"Hold seat {listing.SeatKey} at {listing.Source}"));

            if (req.Scenario == Scenario.CardDeclined)
            {
                _held.Remove(id);
                _available[listing.Id] = listing;
                _money.Add(new(id, "declined", listing.PriceCents));
                steps.Add(S($"Authorize {Usd(listing.PriceCents)}: card declined", "failed"));
                steps.Add(S("Hold released; seat is back on sale", "compensated"));
                return Save(req.IdempotencyKey, Done("declined", "The card was declined. The seat is back on sale."));
            }

            _money.Add(new(id, "authorized", listing.PriceCents));
            steps.Add(S($"Authorize {Usd(listing.PriceCents)}"));

            if (req.Scenario is Scenario.ConfirmTimeoutBooked or Scenario.ConfirmTimeoutNotBooked)
            {
                _pending[id] = (listing, req.Scenario == Scenario.ConfirmTimeoutBooked, req.IdempotencyKey);
                steps.Add(S($"Confirm at {listing.Source}: no answer before the timeout", "unknown"));
                steps.Add(S("Money stays authorized and the seat stays held until the source is asked again", "unknown"));
                return Save(req.IdempotencyKey, Done("pending", "We do not know yet whether the source booked it. Reconcile to find out."));
            }

            steps.Add(S($"Confirm at {listing.Source}"));
            return Save(req.IdempotencyKey, Capture(id, listing, "purchase", listing.PriceCents, steps));
        }
    }

    Order Capture(string id, Listing listing, string kind, long cents, List<Step> steps)
    {
        _held.Remove(id);
        _sold.Add(listing.SeatKey, id);
        _money.Add(new(id, "captured", cents));
        steps.Add(S($"Capture {Usd(cents)} and issue the ticket"));
        return new(id, kind, listing.SeatKey, listing.Source, cents, "confirmed", $"Seat {listing.SeatKey} is yours.", steps);
    }

    public Result? Reconcile(string orderId)
    {
        lock (_gate)
        {
            if (!_pending.Remove(orderId, out var p)) return null;
            var order = _orders.First(o => o.Id == orderId);
            var steps = order.Steps.ToList();
            if (p.PartnerBooked)
            {
                steps.Add(S($"Ask {p.Listing.Source} for the booking: found"));
                return Save(p.Key, Capture(orderId, p.Listing, order.Kind, p.Listing.PriceCents, steps));
            }

            _held.Remove(orderId);
            _available[p.Listing.Id] = p.Listing;
            _money.Add(new(orderId, "voided", p.Listing.PriceCents));
            steps.Add(S($"Ask {p.Listing.Source} for the booking: none", "failed"));
            steps.Add(S("Authorization voided; seat is back on sale", "compensated"));
            return Save(p.Key, order with { Status = "voided", Message = "The source never booked it. You were not charged.", Steps = steps });
        }
    }
}
