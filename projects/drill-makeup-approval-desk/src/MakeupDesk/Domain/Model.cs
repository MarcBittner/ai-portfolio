using System.Globalization;

namespace MakeupDesk.Domain;

public static class Status
{
    public const string Open = "Open", Approved = "Approved", Returned = "Returned";
}

public static class Role
{
    public const string Approver = "Approver", Clerk = "Clerk", Member = "Member";
}

public sealed record Member(int Id, string Name, string Role, string IdNumber);

/// <summary>A scheduled drill (counts periods) or active duty orders (block the whole day).</summary>
public sealed record Duty(int MemberId, DateOnly Day, string Kind, int Periods)
{
    public const string Drill = "Drill", Orders = "Orders";
}

public sealed record MakeupDay(DateOnly Day, string Supervisor, int Seats);

public sealed record UnitRules(int WindowDays, int HoursPerPeriod);

public sealed record Request(
    int Id, int MemberId, DateOnly Missed, int Periods, bool Excused, string Reason,
    DateOnly Day, TimeOnly Starts, TimeOnly Ends,
    string Status, int Version, string? DecidedBy, string? Note);

public sealed record AuditLine(int Id, DateTime At, string Who, string What);

public sealed record State(
    DateOnly Today, UnitRules Rules,
    IReadOnlyList<Member> Members, IReadOnlyList<Duty> Duties,
    IReadOnlyList<MakeupDay> Days, IReadOnlyList<Request> Requests)
{
    public const int PeriodsPerDay = 2;

    public Member Member(int id) => Members.First(m => m.Id == id);

    public IEnumerable<Request> ApprovedOn(DateOnly day, int exceptRequest = 0) =>
        Requests.Where(r => r.Status == Status.Approved && r.Day == day && r.Id != exceptRequest);

    public State With(Request changed) =>
        this with { Requests = Requests.Select(r => r.Id == changed.Id ? changed : r).ToList() };
}

public static class Calendar
{
    /// <summary>The fiscal year runs from 1 October to 30 September.</summary>
    public static DateOnly YearEnd(DateOnly day) => new(day.Month >= 10 ? day.Year + 1 : day.Year, 9, 30);

    public static string Say(DateOnly day) => day.ToString("ddd d MMM", CultureInfo.InvariantCulture);
}

/// <summary>A refusal the reader can act on. Kind tells the page which recovery to offer.</summary>
public sealed class DeskException(int status, string kind, string message) : Exception(message)
{
    public int Status { get; } = status;
    public string Kind { get; } = kind;
}
