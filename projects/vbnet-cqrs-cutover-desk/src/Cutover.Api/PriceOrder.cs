namespace Cutover.Api;

public record Order(int Quantity, decimal UnitPrice, decimal WeightKg, string CustomerCode);
public record Fixes(bool Rounding, bool Codes, bool Weight);
public record Price(decimal Net, decimal Tax, decimal Shipping, decimal Total);
public record PriceOrderQuery(Order Order, Fixes Fixes) : IQuery<Price>;

public sealed class PriceOrderHandler : IQueryHandler<PriceOrderQuery, Price>
{
    public Price Handle(PriceOrderQuery query)
    {
        var (order, fixes) = query;
        var gross = order.Quantity * order.UnitPrice;
        var rate = order.Quantity >= 100 ? 0.075m : order.Quantity >= 25 ? 0.025m : 0m;

        // First port: AwayFromZero. VB's Math.Round is banker's rounding.
        var mode = fixes.Rounding ? MidpointRounding.ToEven : MidpointRounding.AwayFromZero;
        var net = Math.Round(gross - gross * rate, 2, mode);

        // First port: ordinal match. The legacy file says Option Compare Text.
        var comparison = fixes.Codes ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
        var tax = order.CustomerCode.StartsWith("GOV", comparison) ? 0m : Math.Round(net * 0.0825m, 2, mode);

        // First port: (int) truncates. VB's CInt rounds to the nearest even number.
        var kilos = fixes.Weight ? (int)Math.Round(order.WeightKg, MidpointRounding.ToEven) : (int)order.WeightKg;
        var shipping = kilos <= 5 ? 6m : kilos <= 10 ? 9.5m : kilos <= 25 ? 18m : 32m;

        return new Price(net, tax, shipping, net + tax + shipping);
    }
}
