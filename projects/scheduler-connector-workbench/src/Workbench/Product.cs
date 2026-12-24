namespace Workbench;

public record Customer(string Name, string System, Settings Settings);

public record Ask(string Requirement, string? Setting, string[] Customers);

public record Finding(string Requirement, int Customers, string Verdict, string Who);

public static class Product
{
    public static readonly Customer[] Customers =
    [
        new("Northside Retail", "snowflake", Settings.Default("snowflake") with { TimeoutMinutes = 90, PartialIsWarning = true }),
        new("Harbor Health", "erp", Settings.Default("erp") with { PartialIsWarning = true, MaxAttempts = 6 }),
        new("Ridgeline Freight", "databricks", Settings.Default("databricks") with { TimeoutMinutes = 120 }),
        new("Cobalt Credit Union", "airflow", Settings.Default("airflow") with { PollSeconds = 60 })
    ];

    public static readonly Ask[] Asks =
    [
        new("Long month-end runs must not be cut off", "Timeout", ["Northside Retail", "Ridgeline Freight"]),
        new("Rejected rows should warn, not fail", "Rejected rows", ["Northside Retail", "Harbor Health"]),
        new("Hold the submit until a maintenance window closes", null, ["Harbor Health", "Cobalt Credit Union", "Ridgeline Freight"]),
        new("Send a row count back to the scheduler", null, ["Northside Retail", "Cobalt Credit Union"]),
        new("Route calls through a proxy with a private certificate", null, ["Harbor Health"])
    ];

    public static IEnumerable<Finding> Findings() => Asks
        .Select(a => new Finding(a.Requirement, a.Customers.Length,
            a.Setting is not null ? $"Already a setting: {a.Setting}"
            : a.Customers.Length >= 2 ? "Build into the product" : "Keep as one customer's script",
            string.Join(", ", a.Customers)))
        .OrderByDescending(f => f.Verdict == "Build into the product").ThenByDescending(f => f.Customers);
}
