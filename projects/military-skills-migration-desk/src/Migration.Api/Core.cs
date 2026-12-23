using System.Globalization;

namespace Migration.Api;

public record Course(string Title, int Hours, DateOnly Completed);
public record ServiceRecord(string Id, string Name, string Code, IReadOnlyList<Course> Courses)
{
    public string Line() => string.Join('|', Id, Name, Code,
        string.Join(';', Courses.Select(c => $"{c.Completed:yyyy-MM-dd}~{c.Hours}~{c.Title}")));
}
public record Result(string Credential, string Status, int CreditHours, int CountedHours, int ShortHours);
public record Difference(string Id, string Name, string Code, Result Legacy, Result Port, string[] Causes);

/// <summary>Faults of the first port; a fix switches one of them off.</summary>
public record Fix(string Id, string Title, string Detail);

public static class Port
{
    public static readonly DateOnly AsOf = new(2026, 12, 1);

    public static readonly Fix[] Fixes =
    [
        new("window", "Count the boundary day", "Java counts a course completed exactly five years ago. The port used a strict greater-than."),
        new("credit", "Truncate credit hours per course", "Java divides each course by 15 with integer division. The port rounded the total."),
        new("code", "Ignore case in occupation codes", "Java uses equalsIgnoreCase. The port compared exactly, so lower-case codes from old records found no pathway."),
    ];

    static readonly (string Prefix, string Credential, int Required)[] Pathways =
    [
        ("68W", "Emergency Medical Technician", 150),
        ("25B", "Security+ (IT security)", 120),
        ("91B", "Automotive service technician", 200),
        ("88M", "Commercial driver's license", 80),
    ];

    public static Result Evaluate(ServiceRecord record, IReadOnlySet<string> fixes)
    {
        var comparison = fixes.Contains("code") ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
        var path = Pathways.FirstOrDefault(p => record.Code.StartsWith(p.Prefix, comparison));
        if (path.Prefix is null) return new("No pathway", "No pathway", 0, 0, 0);

        var cutoff = AsOf.AddYears(-5);
        var current = record.Courses
            .Where(c => fixes.Contains("window") ? c.Completed >= cutoff : c.Completed > cutoff)
            .ToList();
        var counted = current.Sum(c => c.Hours);
        var credit = fixes.Contains("credit")
            ? current.Sum(c => c.Hours / 15)
            : (int)Math.Round(counted / 15.0, MidpointRounding.AwayFromZero);
        var required = path.Required - (record.Code.Length >= 5 && record.Code[3] >= '2' ? 30 : 0);
        var shortBy = Math.Max(0, required - counted);
        var status = shortBy == 0 ? "Eligible" : counted * 2 >= required ? "Partly met" : "Not yet";
        return new(path.Credential, status, credit, counted, shortBy);
    }

    public static Result ParseLegacy(string line)
    {
        var f = line.Split('|');
        return new(f[1], f[2], int.Parse(f[3], CultureInfo.InvariantCulture),
            int.Parse(f[4], CultureInfo.InvariantCulture), int.Parse(f[5], CultureInfo.InvariantCulture));
    }

    public static List<Difference> Compare(IReadOnlyList<ServiceRecord> records,
        IReadOnlyDictionary<string, Result> legacy, IReadOnlySet<string> fixes)
    {
        var differences = new List<Difference>();
        foreach (var record in records)
        {
            var port = Evaluate(record, fixes);
            if (port == legacy[record.Id]) continue;
            var causes = Fixes.Where(f => !fixes.Contains(f.Id))
                .Where(f => Evaluate(record, new HashSet<string>(fixes) { f.Id }) != port)
                .Select(f => f.Id).ToArray();
            differences.Add(new(record.Id, record.Name, record.Code, legacy[record.Id], port, causes));
        }
        return differences;
    }
}

public static class Sample
{
    static readonly string[] First = ["Avery", "Blake", "Casey", "Devon", "Ellis", "Frankie", "Harper", "Jordan"];
    static readonly string[] Last = ["Ames", "Brandt", "Castillo", "Dorsey", "Ibarra"];
    static readonly (string Code, string[] Courses)[] Trades =
    [
        ("68W", ["Combat medic course", "Trauma care refresher", "Field hospital rotation"]),
        ("25B", ["IT specialist course", "Network defense basics", "Help desk practicum"]),
        ("91B", ["Wheeled vehicle mechanic course", "Diesel engine repair", "Recovery operations"]),
        ("88M", ["Motor transport operator course", "Hazardous cargo handling", "Heavy vehicle refresher"]),
    ];

    public static readonly IReadOnlyList<ServiceRecord> Records = Build();

    static List<ServiceRecord> Build()
    {
        var cutoff = Port.AsOf.AddYears(-5);
        var records = new List<ServiceRecord>();
        for (var i = 0; i < 40; i++)
        {
            var trade = Trades[i % 4];
            var code = trade.Code + (i % 3 == 0 ? "20" : "10");
            if (i % 13 == 5) code = code.ToLowerInvariant();
            var courses = Enumerable.Range(0, 3).Select(n => new Course(
                trade.Courses[n],
                20 + (i * 7 + n * 23) % 61,
                i % 11 == 3 && n == 0 ? cutoff : Port.AsOf.AddDays(-200 - (i * 97 + n * 331) % 1500))).ToList();
            records.Add(new($"SM-{101 + i}", $"{First[i % 8]} {Last[i % 5]}", code, courses));
        }
        return records;
    }
}
