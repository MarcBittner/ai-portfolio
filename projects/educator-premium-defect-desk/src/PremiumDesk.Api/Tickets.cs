using System.Globalization;

namespace PremiumDesk;

public sealed record Ticket(
    string Id, string Number, string Severity, string Title, string Report, string Design, string Cause,
    string[] Log, QuoteRequest Repro);

public sealed record Check(string Name, string Expected, Func<Variant, string> Run);

public sealed record CheckResult(string Name, string Expected, string Actual, bool Passed);

public static class Tickets
{
    public static readonly Ticket[] All =
    [
        new("renewal", "INC-2041", "High", "Quote page fails for a policy starting 29 February",
            "A school counselor picked 29 February 2028 as the start date and got an error page.",
            "A policy renews on the same date one year later. A 29 February start renews on 28 February.",
            "The code builds next year's date from the same day number. 29 February does not exist in 2029.",
            [
                "2028-02-14 08:12:07 INFO  GET /api/quote vehicle=sedan miles=9000 start=2028-02-29",
                "2028-02-14 08:12:07 ERROR ArgumentOutOfRangeException: Year, Month, and Day parameters describe an un-representable DateTime.",
                "2028-02-14 08:12:07 ERROR    at PremiumDesk.Rules.RenewalShipped(DateOnly start)",
            ],
            new("sedan", 9000, true, new DateOnly(2028, 2, 29))),
        new("payments", "INC-2038", "Medium", "Monthly payments do not add up to the annual premium",
            "Billing found a teacher whose twelve payments total a few cents less than the quoted premium.",
            "Twelve monthly payments total the annual premium to the cent. The last payment takes the difference.",
            "Each month is rounded on its own, so the rounding error is repeated twelve times.",
            [
                "2027-03-02 06:00:11 INFO  billing schedule run started",
                "2027-03-02 06:00:12 WARN  billing scheduleTotal=791.16 differs from annual=791.20",
            ],
            new("suv", 9000, true, new DateOnly(2027, 3, 1))),
        new("mileage", "INC-2033", "Medium", "Low-mileage discount missing at exactly 7,500 miles",
            "A retired principal drives 7,500 miles a year and was quoted the standard mileage rate.",
            "7,500 miles or fewer: factor 0.90. 7,501 to 15,000: factor 1.00. Above 15,000: factor 1.15.",
            "Both band limits use 'less than' where the design says 'or fewer'. The 15,000 limit is wrong too.",
            [
                "2027-01-19 14:40:02 INFO  GET /api/quote vehicle=sedan miles=7500",
                "2027-01-19 14:40:02 INFO  rating vehicle=sedan miles=7500 mileageFactor=1.00 annual=662.40",
            ],
            new("sedan", 7500, true, new DateOnly(2027, 2, 1))),
    ];

    public static Check[] Checks(string ticket) => ticket switch
    {
        "mileage" =>
        [
            Miles(7499, "0.90"), Miles(7500, "0.90"), Miles(7501, "1.00"),
            Miles(15000, "1.00"), Miles(15001, "1.15"),
        ],
        "payments" =>
        [
            Total("791.20"), Total("662.40"), Total("1000.00"), Total("745.30"),
        ],
        "renewal" =>
        [
            Renews("2028-02-29", "2029-02-28"), Renews("2027-03-01", "2028-03-01"),
            Renews("2027-06-15", "2028-06-15"), Renews("2028-02-28", "2029-02-28"),
        ],
        _ => throw new ArgumentException($"unknown ticket {ticket}"),
    };

    public static CheckResult[] Run(string ticket, Variant v) =>
        Checks(ticket).Select(c =>
        {
            string actual;
            try { actual = c.Run(v); }
            catch (ArgumentOutOfRangeException) { actual = "exception"; }
            return new CheckResult(c.Name, c.Expected, actual, actual == c.Expected);
        }).ToArray();

    private static string Money(decimal d) => d.ToString("0.00", CultureInfo.InvariantCulture);

    private static Check Miles(int miles, string factor) =>
        new($"{miles.ToString("N0", CultureInfo.InvariantCulture)} miles gives factor", factor,
            v => Money(Rules.Mileage(v, miles)));

    private static Check Total(string annual) =>
        new($"12 payments for ${annual} total", annual,
            v => Money(Rules.Payments(v, decimal.Parse(annual, CultureInfo.InvariantCulture)).Sum()));

    private static Check Renews(string start, string expected) =>
        new($"start {start} renews on", expected,
            v => Rules.Renewal(v, DateOnly.ParseExact(start, "yyyy-MM-dd", CultureInfo.InvariantCulture))
                .ToString("yyyy-MM-dd", CultureInfo.InvariantCulture));
}
