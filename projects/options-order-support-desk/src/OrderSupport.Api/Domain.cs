namespace OrderSupport.Api;

public enum Side { Buy, Sell }

public record Series(string Id, string Underlying, bool IsCall, double Strike, double Years, double Vol, int Limit)
{
    public const int Multiplier = 100;
}

public record Tick(int At, string Underlying, double Price);

/// <summary>Price is null when the order is priced by the pipeline (algo orders).</summary>
public record OrderRequest(int At, string Id, string Source, string SeriesId, Side Side, int Qty, double? Price);

public record FillReport(int At, string OrderId, string ExecId, int Qty, string Note = "");

public record Session(IReadOnlyList<Series> Series, IReadOnlyList<Tick> Ticks, IReadOnlyList<OrderRequest> Orders, IReadOnlyList<FillReport> Fills);

public record Step(int At, string Stage, string Status, string Detail);

public class Order(OrderRequest request)
{
    public OrderRequest Request { get; } = request;
    public double Price { get; set; }
    public bool Sent { get; set; }
    public int Filled { get; set; }
    public List<Step> Trace { get; } = [];
    public int Signed => Request.Side == Side.Buy ? Request.Qty : -Request.Qty;
    public int Working => Sent ? Math.Sign(Signed) * Math.Max(0, Request.Qty - Filled) : 0;

    public void Log(int at, string stage, string status, string detail) => Trace.Add(new Step(at, stage, status, detail));
}

public static class Clock
{
    public static string Format(int ms) => TimeSpan.FromMilliseconds(34_200_000 + ms).ToString(@"hh\:mm\:ss\.fff");
}
