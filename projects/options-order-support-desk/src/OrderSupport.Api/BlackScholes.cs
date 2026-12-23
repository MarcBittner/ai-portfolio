namespace OrderSupport.Api;

public record Greeks(double Price, double Delta, double Vega);

public static class BlackScholes
{
    public const double Rate = 0.04;

    public static Greeks Value(Series s, double spot)
    {
        var sd = s.Vol * Math.Sqrt(s.Years);
        var d1 = (Math.Log(spot / s.Strike) + (Rate + s.Vol * s.Vol / 2) * s.Years) / sd;
        var d2 = d1 - sd;
        var disc = s.Strike * Math.Exp(-Rate * s.Years);
        var price = s.IsCall ? spot * Cdf(d1) - disc * Cdf(d2) : disc * Cdf(-d2) - spot * Cdf(-d1);
        var delta = s.IsCall ? Cdf(d1) : Cdf(d1) - 1;
        var vega = spot * Math.Sqrt(s.Years) * Math.Exp(-d1 * d1 / 2) / Math.Sqrt(2 * Math.PI) / 100;
        return new Greeks(price, delta, vega);
    }

    // Abramowitz and Stegun 26.2.17, error below 7.5e-8.
    private static double Cdf(double x)
    {
        var k = 1 / (1 + 0.2316419 * Math.Abs(x));
        var poly = k * (0.319381530 + k * (-0.356563782 + k * (1.781477937 + k * (-1.821255978 + k * 1.330274429))));
        var tail = Math.Exp(-x * x / 2) / Math.Sqrt(2 * Math.PI) * poly;
        return x >= 0 ? 1 - tail : tail;
    }
}
