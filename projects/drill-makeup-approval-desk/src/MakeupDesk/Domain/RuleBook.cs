using static MakeupDesk.Domain.Calendar;

namespace MakeupDesk.Domain;

/// <summary>One rule applied to one request: what the rule asks, and the fact that decided it.</summary>
public sealed record Check(string Rule, string Asks, bool Passed, string Fact);

public static class RuleBook
{
    public static DateOnly LastDay(State s, Request r)
    {
        var window = r.Missed.AddDays(s.Rules.WindowDays);
        var yearEnd = YearEnd(r.Missed);
        return window < yearEnd ? window : yearEnd;
    }

    public static bool CanEverBeMadeUp(State s, Request r) => r.Excused && LastDay(s, r) > s.Today;

    /// <summary>All rules for the request on the day and hours it carries, seats included.</summary>
    public static IReadOnlyList<Check> Checks(State s, Request r)
    {
        var makeupDay = s.Days.FirstOrDefault(d => d.Day == r.Day);
        var taken = s.ApprovedOn(r.Day, r.Id).Count();
        var hours = (r.Ends - r.Starts).TotalHours;
        if (r.Ends <= r.Starts) hours = 0;
        var need = r.Periods * s.Rules.HoursPerPeriod;
        var orders = s.Duties.Any(d => d.MemberId == r.MemberId && d.Day == r.Day && d.Kind == Duty.Orders);
        var scheduled = s.Duties.Where(d => d.MemberId == r.MemberId && d.Day == r.Day && d.Kind == Duty.Drill).Sum(d => d.Periods);
        var other = s.ApprovedOn(r.Day, r.Id).FirstOrDefault(o => o.MemberId == r.MemberId);
        var window = r.Missed.AddDays(s.Rules.WindowDays);
        var yearEnd = YearEnd(r.Missed);

        return
        [
            new("excused", "The absence was excused", r.Excused,
                r.Excused ? "Marked excused" : "Marked unexcused, so it cannot be made up"),
            new("ahead", "Approved before the day it is worked", r.Day > s.Today,
                r.Day > s.Today ? $"{Say(r.Day)} is {r.Day.DayNumber - s.Today.DayNumber} days away" : $"{Say(r.Day)} is not after today"),
            new("year", "Same fiscal year as the missed drill", r.Day <= yearEnd,
                r.Day <= yearEnd ? $"The year closes {Say(yearEnd)}" : $"{Say(r.Day)} is after the year closes on {Say(yearEnd)}"),
            new("window", $"Within {s.Rules.WindowDays} days of the missed drill", r.Day <= window,
                $"{Say(r.Missed)} plus {s.Rules.WindowDays} days is {Say(window)}"),
            new("hours", $"{s.Rules.HoursPerPeriod} hours for each period", hours >= need,
                $"{Periods(r.Periods)} {(r.Periods == 1 ? "needs" : "need")} {need} hours, the request has {hours:0.#}"),
            new("orders", "Not on active duty orders that day", !orders,
                orders ? $"On orders {Say(r.Day)}, which would pay the day twice" : "No orders that day"),
            new("daily", $"At most {State.PeriodsPerDay} periods in one day", other is null && scheduled + r.Periods <= State.PeriodsPerDay,
                other is not null ? $"Already has a make-up approved {Say(r.Day)}"
                : scheduled > 0 ? $"{Periods(scheduled)} of regular drill that day, plus {r.Periods}"
                : $"{Periods(r.Periods)} that day"),
            new("seat", "A supervised day with a free seat", makeupDay is not null && taken < makeupDay.Seats,
                makeupDay is null ? $"No supervisor is set for {Say(r.Day)}"
                : $"{taken} of {makeupDay.Seats} seats taken, {makeupDay.Supervisor} supervises"),
        ];
    }

    public static string Periods(int n) => n == 1 ? "1 period" : $"{n} periods";

    /// <summary>True when only the day matters: hours can be changed with the member, the other rules cannot.</summary>
    public static bool DayWorks(State s, Request r, DateOnly day) =>
        Checks(s, r with { Day = day }).All(c => c.Passed || c.Rule == "hours");
}
