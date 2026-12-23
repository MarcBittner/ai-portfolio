namespace OrderSupport.Api;

public record Fixes(bool Duplicates, bool Stale, bool Working)
{
    public static Fixes Parse(string? list)
    {
        var set = (list ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries);
        return new Fixes(set.Contains("duplicates"), set.Contains("stale"), set.Contains("working"));
    }
}

public record Position(string Series, int Desk, int Clearing, int Limit, double Theo);
public record Alert(string Id, string Fix, string OrderId, string Title, string Detail);
public record Totals(double DeskPnl, double ClearingPnl, double DeltaShares, double Vega);
public record Result(List<Order> Orders, List<Position> Positions, List<Alert> Alerts, Totals Totals);

public static class Engine
{
    public const int MaxAgeMs = 500;
    private const double Edge = 0.02;

    public static Result Run(Session session, Fixes fixes)
    {
        IMarketData data = fixes.Stale ? new FreshOnlyCache(MaxAgeMs) : new LastValueCache();
        IRiskGate risk = fixes.Working ? new WorkingOrderRiskGate() : new FilledOnlyRiskGate();
        IFillBook book = fixes.Duplicates ? new ExecIdFillBook() : new AppendFillBook();

        var series = session.Series.ToDictionary(s => s.Id);
        var orders = new Dictionary<string, Order>();
        var desk = series.Keys.ToDictionary(k => k, _ => 0);
        var clearing = series.Keys.ToDictionary(k => k, _ => 0);
        var executions = new HashSet<string>();
        double deskCash = 0, clearingCash = 0;
        var alerts = new List<Alert>();

        var events = session.Ticks.Select(t => (t.At, Kind: 0, Event: (object)t))
            .Concat(session.Orders.Select(o => (o.At, Kind: 1, Event: (object)o)))
            .Concat(session.Fills.Select(f => (f.At, Kind: 2, Event: (object)f)))
            .OrderBy(e => e.At).ThenBy(e => e.Kind);

        foreach (var (at, _, ev) in events)
        {
            switch (ev)
            {
                case Tick t:
                    data.Apply(t);
                    break;
                case OrderRequest r:
                    var order = new Order(r);
                    Route(order, series[r.SeriesId], data, risk, desk[r.SeriesId], orders.Values, alerts);
                    orders[r.Id] = order;
                    break;
                case FillReport f:
                    var o = orders[f.OrderId];
                    if (!o.Sent) break;
                    var id = o.Request.SeriesId;
                    var signed = o.Request.Side == Side.Buy ? f.Qty : -f.Qty;
                    var cash = -signed * o.Price * Series.Multiplier;
                    var first = executions.Add(f.ExecId);
                    if (first) { clearing[id] += signed; clearingCash += cash; o.Filled += f.Qty; }
                    var note = f.Note.Length > 0 ? $" ({f.Note})" : "";
                    if (!book.Accept(f))
                    {
                        o.Log(at, "Fills", "ok", $"execution {f.ExecId}{note} already booked, ignored");
                        break;
                    }
                    desk[id] += signed;
                    deskCash += cash;
                    o.Log(at, "Fills", first ? "ok" : "bad", $"execution {f.ExecId}: {f.Qty} at {o.Price:F2}{note}{(first ? "" : ", booked a second time")}");
                    var over = Math.Abs(clearing[id]) > series[id].Limit;
                    o.Log(at, "Position", first && !over ? "ok" : "bad",
                        $"desk position {desk[id]}, exchange clearing {clearing[id]}{(over ? $", over the limit of {series[id].Limit}" : "")}");
                    if (!first)
                        alerts.Add(new Alert("break", "duplicates", f.OrderId, $"Position break in {id}",
                            $"The desk book shows {desk[id]} contracts. Exchange clearing shows {clearing[id]}."));
                    if (first && over)
                        alerts.Add(new Alert("limit", "working", f.OrderId, $"Position limit broken in {id}",
                            $"Clearing position {clearing[id]} is over the limit of {series[id].Limit}."));
                    break;
            }
        }

        var latest = session.Ticks.GroupBy(t => t.Underlying).ToDictionary(g => g.Key, g => g.MaxBy(t => t.At)!.Price);
        var marks = series.Values.ToDictionary(s => s.Id, s => BlackScholes.Value(s, latest[s.Underlying]));
        double Value(Dictionary<string, int> pos) => pos.Sum(p => p.Value * Series.Multiplier * marks[p.Key].Price);
        var positions = series.Values.Select(s => new Position(s.Id, desk[s.Id], clearing[s.Id], s.Limit, Math.Round(marks[s.Id].Price, 2))).ToList();
        var totals = new Totals(
            Math.Round(deskCash + Value(desk)), Math.Round(clearingCash + Value(clearing)),
            Math.Round(desk.Sum(p => p.Value * Series.Multiplier * marks[p.Key].Delta)),
            Math.Round(desk.Sum(p => p.Value * Series.Multiplier * marks[p.Key].Vega)));
        return new Result([.. orders.Values], positions, alerts, totals);
    }

    private static void Route(Order order, Series s, IMarketData data, IRiskGate risk, int position, IEnumerable<Order> others, List<Alert> alerts)
    {
        var r = order.Request;
        if (!data.TryGet(s.Underlying, r.At, out var tick, out var why))
        {
            order.Log(r.At, "Market data", "blocked", why);
            return;
        }
        var age = r.At - tick.At;
        var stale = age > Engine.MaxAgeMs;
        order.Log(r.At, "Market data", stale ? "bad" : "ok", $"{s.Underlying} {tick.Price:F2}, {age} ms old");
        var theo = BlackScholes.Value(s, tick.Price).Price;
        order.Price = r.Price ?? Math.Round(theo + (r.Side == Side.Buy ? -Edge : Edge), 2);
        order.Log(r.At, "Pricer", stale ? "bad" : "ok", $"theo {theo:F2}, order price {order.Price:F2}");

        var decision = risk.Check(order, s, theo, position, others);
        order.Log(r.At, "Risk check", decision.Ok ? "ok" : "blocked", decision.Detail);
        if (!decision.Ok) return;
        order.Sent = true;
        order.Log(r.At, "Gateway", "ok", $"sent to exchange: {r.Side} {r.Qty} {s.Id} at {order.Price:F2}");
        if (stale)
            alerts.Add(new Alert("stale", "stale", r.Id, $"Order priced on an old {s.Underlying} price",
                $"{r.Side} {r.Qty} {s.Id} went out at {order.Price:F2} using a price {age} ms old."));
    }
}
