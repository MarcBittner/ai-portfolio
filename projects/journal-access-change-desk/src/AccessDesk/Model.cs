using System.Text.Json.Serialization;

namespace AccessDesk;

public record Customer(string Id, string Name, List<string> Networks);
public record Title(string Id, string Name);
public record Membership(string Package, string Title, DateOnly From, DateOnly? To);
public record Agreement(string Id, string Customer, string Product, DateOnly Start, DateOnly End, DateOnly IssuesFrom, bool KeepsPaidYears, bool Signed);

/// <summary>What was sold. A change to the site never touches this.</summary>
public record Contracts(List<Customer> Customers, List<Title> Titles, List<Membership> Packages, List<Agreement> Agreements);

/// <summary>ExtraUntil is time given by hand. It is apart from End because End also decides which years a library keeps.</summary>
public record AccessRow(string Id, string Agreement, string Customer, string Product, DateOnly Start, DateOnly End, DateOnly IssuesFrom, bool KeepsPaidYears, DateOnly? ExtraUntil = null);
public record AddressRange(string Id, string Customer, string Block);
public record Hold(string Package, string Title, DateOnly Until);

[JsonConverter(typeof(JsonStringEnumConverter<PackageRule>))]
public enum PackageRule { Today, IssueDate }

/// <summary>What the delivery site runs on. Every version stores one of these.</summary>
public record Site(int GraceDays, PackageRule PackageRule, List<AccessRow> Rows, List<AddressRange> Ranges, List<Hold> Holds);

public record Read(DateOnly Date, string Address, string Network, string Title, DateOnly Issued, bool Free, bool Open, int Count);

[JsonConverter(typeof(JsonStringEnumConverter<Basis>))]
public enum Basis { None, Free, Term, Grace, Extra, Kept }
public record Step(string Ask, string Say, bool Ok);
public record Decision(bool Open, Basis Basis, string? LineId, List<string> Customers, List<Step> Steps, bool ByHold = false);

[JsonConverter(typeof(JsonStringEnumConverter<Verdict>))]
public enum Verdict { RightlyOpen, RightlyRefused, LockedOut, Leaked, Unproven }

public class Refused(params string[] errors) : Exception(string.Join(" ", errors))
{
    public string[] Errors { get; } = errors;
}

public static class Say
{
    public static string Day(DateOnly d) => d.ToString("d MMM yyyy", System.Globalization.CultureInfo.InvariantCulture);
    public static string Count(int n, string one, string? many = null) => $"{n:N0} {(n == 1 ? one : many ?? one + "s")}";
}
