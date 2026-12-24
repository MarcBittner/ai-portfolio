using BillingDesk.Api.Changes;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Query;

namespace BillingDesk.Api;

public sealed record WorkItem(string Id, string Title, string Area, string Request, string File);
public sealed record Check(string RuleId, string Name, string Expected, string Actual, bool Passed);
public sealed record Run(IReadOnlyList<Check> Checks, string Impact, string? Sql)
{
    public bool Passed => Checks.All(c => c.Passed);
}

public static class Work
{
    public static readonly IReadOnlyList<WorkItem> Items =
    [
        new("WI-212", "Add the 18% fuel surcharge", "invoice totals", "Finance wants an 18% fuel surcharge on every new invoice.", "Fuel"),
        new("WI-215", "Speed up the open invoices list", "the open invoices query", "The collections screen is slow. Make the open invoices list faster.", "Open"),
        new("WI-219", "Tidy up the detention charge", "detention charges", "Refactor the detention charge code so it is easier to read. Behaviour must not change.", "Detention"),
    ];

    public static readonly string[] Versions = ["current", "draft", "fixed"];

    public static string Label(string version) => version == "fixed" ? "corrected change" : $"{version} version";

    public static string Source(WorkItem item, string version) =>
        Knowledge.Resource("change:" + item.File + char.ToUpperInvariant(version[0]) + version[1..]);

    static T Pick<T>(string version, T current, T draft, T @fixed) => version switch
    {
        "current" => current,
        "draft" => draft,
        "fixed" => @fixed,
        _ => throw new ArgumentOutOfRangeException(nameof(version)),
    };

    static string Money(decimal value) => value.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture);

    static Check Equal(string rule, string name, decimal expected, decimal actual) =>
        new(rule, name, Money(expected), Money(actual), expected == actual);

    static Invoice Load(decimal linehaul = 0, decimal extra = 0, decimal wait = 0, bool reefer = false) =>
        new() { Linehaul = linehaul, Accessorials = extra, WaitHours = wait, Refrigerated = reefer };

    public static Run Execute(WorkItem item, string version, BillingDb db) => item.Id switch
    {
        "WI-212" => Fuel(Pick<IInvoiceTotal>(version, new FuelCurrent(), new FuelDraft(), new FuelFixed()), db),
        "WI-215" => Open(Pick<IOpenInvoices>(version, new OpenCurrent(), new OpenDraft(), new OpenFixed()), db),
        "WI-219" => Detention(Pick<IDetention>(version, new DetentionCurrent(), new DetentionDraft(), new DetentionFixed()), db),
        _ => throw new ArgumentOutOfRangeException(nameof(item)),
    };

    static Run Fuel(IInvoiceTotal code, BillingDb db)
    {
        Check[] checks =
        [
            Equal("BR-01", "Plain 1000.00 load carries the surcharge", 1180.00m, code.Total(Load(1000m))),
            Equal("BR-01", "200.00 of extra charges is not surcharged", 1380.00m, code.Total(Load(1000m, 200m))),
            Equal("BR-02", "Half a cent rounds up, not to even", 295.30m, code.Total(Load(250.25m))),
        ];
        var right = new FuelFixed();
        var rows = db.Invoices.AsNoTracking().ToList();
        var wrong = rows.Where(r => code.Total(r) != right.Total(r)).ToList();
        var gap = wrong.Sum(r => code.Total(r) - right.Total(r));
        var impact = wrong.Count == 0 ? $"All {rows.Count} sample invoices are billed correctly."
            : $"{wrong.Count} of {rows.Count} sample invoices billed wrongly, net {(gap < 0 ? "under" : "over")} by {Money(Math.Abs(gap))}.";
        return new(checks, impact, null);
    }

    public static Run Open(IOpenInvoices code, BillingDb db)
    {
        var query = code.Open(db);
        var rows = query.AsNoTracking().ToList();
        var voided = rows.Count(r => r.Voided);
        var disputed = rows.Count(r => r.Status == "Disputed");
        var inDatabase = query.Provider is IAsyncQueryProvider;
        Check[] checks =
        [
            new("BR-03", "No voided invoice is listed", "0", voided.ToString(), voided == 0),
            new("BR-03", "No disputed invoice is listed", "0", disputed.ToString(), disputed == 0),
            new("ARCH-01", "Filtering happens in the database", "in the query", inDatabase ? "in the query" : "after loading every row", inDatabase),
        ];
        var extra = rows.Where(r => r.Voided || r.Status != "Open").Sum(r => r.Linehaul + r.Accessorials);
        var impact = extra == 0 ? $"{rows.Count} invoices listed, all collectable."
            : $"Collections would chase {Money(extra)} that is not owed yet or at all.";
        return new(checks, impact, inDatabase ? query.ToQueryString() : null);
    }

    static Run Detention(IDetention code, BillingDb db)
    {
        Check[] checks =
        [
            Equal("BR-04", "Dry load, 2.00 h wait is free", 0m, code.Charge(Load(wait: 2m))),
            Equal("BR-04", "Dry load, 2.25 h bills one started hour", 60m, code.Charge(Load(wait: 2.25m))),
            Equal("BR-04", "Refrigerated load, 1.50 h bills one hour", 60m, code.Charge(Load(wait: 1.5m, reefer: true))),
        ];
        var right = new DetentionFixed();
        var rows = db.Invoices.AsNoTracking().ToList();
        var gap = rows.Sum(r => right.Charge(r) - code.Charge(r));
        var impact = gap == 0 ? $"Detention on all {rows.Count} sample invoices is unchanged."
            : $"Detention revenue of {Money(gap)} would silently disappear across {rows.Count} sample invoices.";
        return new(checks, impact, null);
    }
}
