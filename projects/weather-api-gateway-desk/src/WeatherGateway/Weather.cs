namespace WeatherGateway;

public record Site(string Id, string Name, double Latitude, double Longitude);
public record Hour(DateTimeOffset Time, double TemperatureC, double WindKph, double RainMm, int RainChancePct);
public record Observation(DateTimeOffset Time, double RadarRainMm, double ForecastRainMm);
public record Accuracy(string SiteId, string Site, double MeanErrorMm, string Quality);

public class Weather(TimeProvider clock)
{
    public const double ReviewAboveMm = 2.0;

    public static readonly List<Site> Sites =
    [
        new("north-feeder", "North Feeder Yard", 38.31, -85.72),
        new("river-bend", "River Bend Fields", 37.98, -86.14),
        new("cedar-bluff", "Cedar Bluff Substation", 38.05, -84.91),
    ];

    private DateTimeOffset ThisHour()
    {
        var now = clock.GetUtcNow();
        return new(now.Year, now.Month, now.Day, now.Hour, 0, 0, TimeSpan.Zero);
    }

    public List<Hour> Forecast(Site site)
    {
        var seed = Sites.IndexOf(site);
        return Enumerable.Range(1, 24).Select(h =>
        {
            var rain = Math.Round(Math.Max(0, 3 * Math.Sin((h + seed * 5) / 4.0)), 1);
            return new Hour(ThisHour().AddHours(h),
                Math.Round(6 + seed + 5 * Math.Sin(h / 5.0), 1),
                Math.Round(14 + 6 * Math.Cos((h + seed) / 3.0), 1),
                rain, Math.Min(95, (int)(rain * 30) + 5));
        }).ToList();
    }

    public List<Observation> Observations(Site site)
    {
        double[] forecast = [0.4, 1.0, 1.6, 2.1, 1.5, 0.8];
        double[] miss = site.Id == "cedar-bluff" ? [1.9, 2.8, 3.4, 4.1, 3.0, 2.2] : [0.2, -0.3, 0.4, -0.2, 0.1, 0.3];
        return forecast.Select((f, i) =>
            new Observation(ThisHour().AddHours(i - 5), Math.Round(Math.Max(0, f + miss[i]), 1), f)).ToList();
    }

    public Accuracy Check(Site site)
    {
        var error = Math.Round(Observations(site).Average(o => Math.Abs(o.RadarRainMm - o.ForecastRainMm)), 2);
        return new(site.Id, site.Name, error, error > ReviewAboveMm ? "under-review" : "verified");
    }
}
