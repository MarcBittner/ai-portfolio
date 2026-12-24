using System.Globalization;
using System.Text.Json.Serialization;

namespace StatementDesk;

/// <summary>Head-office settings for one store. CashStep is the smallest cash amount head office expects.</summary>
public record Store(string Id, string Name, string Entity, string Currency, int Decimals, decimal UsdRate,
    bool PricesIncludeTax, decimal TaxRate, decimal CashStep, decimal DrawerLimit)
{
    public decimal Round(decimal value) => Math.Round(value, Decimals, MidpointRounding.AwayFromZero);

    public decimal TaxOn(decimal amount) =>
        Round(PricesIncludeTax ? amount - amount / (1 + TaxRate) : amount * TaxRate);

    public string Money(decimal value) => value.ToString("N" + Decimals, CultureInfo.InvariantCulture) + " " + Currency;
}

public record Item(string Id, string Name, bool Serial, bool Service, decimal CostUsd,
    IReadOnlyDictionary<string, decimal> Prices, IReadOnlyList<string> Entities);

public record Line(string Item, string? Serial, int Qty, decimal Price, decimal Discount, decimal Amount, decimal Tax);

public record Payment(string Tender, decimal Amount, string? Auth);

public record Txn(string Id, string Store, int Register, int No, string Receipt, string Time,
    IReadOnlyList<Line> Lines, IReadOnlyList<Payment> Payments, decimal Total, string? Excluded = null)
{
    [JsonIgnore] public string ShiftId => $"{Store}/{Register}";
    [JsonIgnore] public decimal Paid => Payments.Sum(p => p.Amount);
    public decimal Of(string tender) => Payments.Where(p => p.Tender == tender).Sum(p => p.Amount);
}

/// <summary>What the register itself reported when the shift closed.</summary>
public record Shift(string Id, string Store, int Register, string PosVersion, int FirstNo, int LastNo,
    decimal CashCounted, IReadOnlyList<int>? AcceptedMissing = null);

public record Settlement(string Auth, string Store, string Receipt, decimal Amount);

public record Journal(string Receipt, string Store, decimal Total);

/// <summary>Before is the piece's count at opening, After what the closing scan of the safe found.</summary>
public record Stock(string Serial, string Item, string Store, int Before, int After)
{
    [JsonIgnore] public string Key => $"{Serial}@{Store}";
}

/// <summary>One business day. Records are immutable, so a copy with changed dictionaries is a cheap dry run.</summary>
public class World
{
    public Dictionary<string, Store> Stores { get; init; } = [];
    public Dictionary<string, Item> Items { get; init; } = [];
    public Dictionary<string, Txn> Txns { get; init; } = [];
    public Dictionary<string, Shift> Shifts { get; init; } = [];
    public Dictionary<string, Stock> Stocks { get; init; } = [];
    public Dictionary<string, Settlement> Settlements { get; init; } = [];
    public Dictionary<string, Journal> Journals { get; init; } = [];
    /// <summary>Sales still sitting in a register's offline store.</summary>
    public Dictionary<string, Txn> Offline { get; init; } = [];
    /// <summary>Evidence that was not supplied. The day in the database has all of it, a pasted file may not.</summary>
    public HashSet<string> Missing { get; init; } = [];

    public bool Has(string evidence) => !Missing.Contains(evidence);
    public IEnumerable<Txn> Live(string store) => Txns.Values.Where(t => t.Store == store && t.Excluded is null);

    public World Copy() => new()
    {
        Stores = new(Stores), Items = new(Items), Txns = new(Txns), Shifts = new(Shifts), Stocks = new(Stocks),
        Settlements = new(Settlements), Journals = new(Journals), Offline = new(Offline), Missing = [.. Missing],
    };
}

/// <summary>A broken validation rule on one sale, or on a shift when Txn is null.</summary>
public record Issue(string Rule, string Store, string? Txn, string? Shift, decimal Gap, string Text, string? Subject = null)
{
    /// <summary>One sale can have several wrong items or serials. Subject names the one that is meant.</summary>
    public string Key => $"{Rule}|{Txn ?? Shift}|{Subject}|{(Rule == "SERIAL" ? Text : "")}";
}

/// <summary>Uploaded sales compared with a source that did not come through the upload.</summary>
public record Control(string Key, string Kind, string Store, string Scope, decimal Expected, decimal Actual, decimal Limit)
{
    public decimal Diff => Actual - Expected;
    public bool Off => Math.Abs(Diff) > Limit;
}

/// <summary>Fits is null when the test could not be made or settles nothing.</summary>
public record Evidence(bool? Fits, string Text);

public record Fix(string Id, string Title, string Detail, Action<World> Apply);

public record Cause(string Id, string Kind, string Title, string Summary, IReadOnlyList<Issue> Issues,
    IReadOnlyList<Evidence> Evidence, string? FollowUp, IReadOnlyList<Fix> Fixes, IReadOnlySet<string> Claims)
{
    public IEnumerable<string> Stores => Issues.Select(i => i.Store).Distinct();
}

public record ControlChange(string Kind, string Scope, string Store, decimal Before, decimal After, bool OffAfter);

/// <summary>Money is "agree", "do not agree", or "not proven" when no source can back what the fix writes.</summary>
public record Verdict(bool Accepted, bool ValidationPasses, string Money, IReadOnlyList<string> Reasons,
    IReadOnlyList<ControlChange> Controls, IReadOnlyList<string> Frees);
