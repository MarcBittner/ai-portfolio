namespace OrderSupport.Api;

public interface IMarketData
{
    void Apply(Tick tick);
    bool TryGet(string underlying, int now, out Tick tick, out string why);
}

/// <summary>The fault: hands out the last price however old it is.</summary>
public class LastValueCache : IMarketData
{
    protected readonly Dictionary<string, Tick> Last = [];
    public void Apply(Tick tick) => Last[tick.Underlying] = tick;

    public virtual bool TryGet(string underlying, int now, out Tick tick, out string why)
    {
        why = "";
        if (Last.TryGetValue(underlying, out tick!)) return true;
        why = $"no price for {underlying}";
        return false;
    }
}

public class FreshOnlyCache(int maxAgeMs) : LastValueCache
{
    public override bool TryGet(string underlying, int now, out Tick tick, out string why)
    {
        if (!base.TryGet(underlying, now, out tick, out why)) return false;
        if (now - tick.At <= maxAgeMs) return true;
        why = $"{underlying} price is {now - tick.At} ms old, limit is {maxAgeMs} ms. No quote.";
        return false;
    }
}

public record RiskDecision(bool Ok, string Detail);

public interface IRiskGate
{
    RiskDecision Check(Order order, Series series, double theo, int position, IEnumerable<Order> others);
}

/// <summary>The fault: the position limit ignores orders that are still working.</summary>
public class FilledOnlyRiskGate : IRiskGate
{
    public const double Collar = 0.20;

    public RiskDecision Check(Order order, Series series, double theo, int position, IEnumerable<Order> others)
    {
        if (Math.Abs(order.Price - theo) > Math.Max(0.10, theo * Collar))
            return new(false, $"price {order.Price:F2} is more than {Collar:P0} from theo {theo:F2}");
        var working = Exposure(order, others);
        var after = position + working + order.Signed;
        var sum = $"counted {position} filled, {working} working, {order.Signed} new";
        return Math.Abs(after) > series.Limit
            ? new(false, $"position would be {after} ({sum}), limit is {series.Limit}")
            : new(true, $"price inside collar; {sum}; limit is {series.Limit}");
    }

    protected virtual int Exposure(Order order, IEnumerable<Order> others) => 0;
}

public class WorkingOrderRiskGate : FilledOnlyRiskGate
{
    protected override int Exposure(Order order, IEnumerable<Order> others) =>
        others.Where(o => o.Request.SeriesId == order.Request.SeriesId && o.Request.Side == order.Request.Side).Sum(o => o.Working);
}

public interface IFillBook
{
    bool Accept(FillReport fill);
}

/// <summary>The fault: books every report, including ones the exchange resends after a reconnect.</summary>
public class AppendFillBook : IFillBook
{
    public bool Accept(FillReport fill) => true;
}

public class ExecIdFillBook : IFillBook
{
    private readonly HashSet<string> _seen = [];
    public bool Accept(FillReport fill) => _seen.Add(fill.ExecId);
}
