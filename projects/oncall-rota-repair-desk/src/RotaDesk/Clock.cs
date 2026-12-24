using System.Collections.Concurrent;
using System.Globalization;

namespace RotaDesk;

public record Shift(DateTimeOffset Start, DateTimeOffset End);

/// <summary>Turns a plan week into real shifts. Every rule about hours, leave and nights is read from these.</summary>
public static class Clock
{
    static readonly ConcurrentDictionary<string, TimeZoneInfo> Zones = new();

    public static TimeZoneInfo Zone(string id) => Zones.GetOrAdd(id, TimeZoneInfo.FindSystemTimeZoneById);

    public static bool KnownZone(string id) => id.Length is > 0 and < 60 && TimeZoneInfo.TryFindSystemTimeZoneById(id, out _);

    public static string Place(string id) => id switch
    {
        "America/New_York" => "Eastern",
        "Asia/Kolkata" => "India",
        _ => id[(id.LastIndexOf('/') + 1)..].Replace('_', ' '),
    };

    public static DateTimeOffset Local(DateTimeOffset t, string zone) => TimeZoneInfo.ConvertTime(t, Zone(zone));

    public static string Text(DateTimeOffset t, string format) => t.ToString(format, CultureInfo.InvariantCulture);

    static DateTimeOffset At(DateTime wall, TimeZoneInfo zone)
    {
        // A wall time skipped by a clock change does not exist; the hour after it does.
        if (zone.IsInvalidTime(wall)) wall = wall.AddHours(1);
        return new DateTimeOffset(wall, zone.GetUtcOffset(wall)).ToUniversalTime();
    }

    public static List<Shift> Shifts(Plan p, int week, int band)
    {
        var zone = Zone(p.HandoverZone);
        var first = p.Start.ToDateTime(TimeOnly.ParseExact(p.HandoverTime, "HH:mm", CultureInfo.InvariantCulture)).AddDays(7 * week);
        return [.. Enumerable.Range(0, 7).Select(d =>
        {
            var start = first.AddDays(d).AddHours(12 * band);
            return new Shift(At(start, zone), At(start.AddHours(12), zone));
        })];
    }

    public static bool InWindow(Shift s, string zone, string window)
    {
        if (window == "any") return true;
        var (from, to) = Window(window)!.Value;
        DateTimeOffset start = Local(s.Start, zone), end = Local(s.End, zone);
        return start.Date == end.Date && start.TimeOfDay >= from.ToTimeSpan() && end.TimeOfDay <= to.ToTimeSpan();
    }

    public static (TimeOnly From, TimeOnly To)? Window(string text)
    {
        var parts = text.Split('-');
        return parts.Length == 2 && TryTime(parts[0], out var a) && TryTime(parts[1], out var b) && a < b ? (a, b) : null;
    }

    public static bool TryTime(string text, out TimeOnly time) =>
        TimeOnly.TryParseExact(text.Trim(), "HH:mm", CultureInfo.InvariantCulture, DateTimeStyles.None, out time);

    /// <summary>A week is not split: leave on any day of its shifts, on the person's own calendar, rules it out.</summary>
    public static bool IsAway(Plan p, Engineer e, int week, int band) => e.Away.Count > 0 && Shifts(p, week, band).Any(s =>
    {
        var from = DateOnly.FromDateTime(Local(s.Start, e.Zone).DateTime);
        var to = DateOnly.FromDateTime(Local(s.End, e.Zone).DateTime.AddTicks(-1));
        return e.Away.Any(a => a.From <= to && a.To >= from);
    });

    /// <summary>More than two hours of an average shift fall between 23:00 and 06:00 on the person's own clock.</summary>
    public static bool IsNight(Plan p, Engineer e, int week, int band) => Shifts(p, week, band).Average(s =>
    {
        double hours = 0;
        for (var t = s.Start; t < s.End; t = t.AddMinutes(30))
            if (Local(t, e.Zone).Hour is >= 23 or < 6) hours += 0.5;
        return hours;
    }) > 2;

    /// <summary>The first day in the plan on which the zone's clock differs from its clock at the start.</summary>
    public static DateOnly? ChangeDay(Plan p, string zone)
    {
        var z = Zone(zone);
        var before = z.GetUtcOffset(p.Start.ToDateTime(new(0, 0)));
        for (var d = p.Start; d < p.Start.AddDays(7 * p.Weeks + 1); d = d.AddDays(1))
            if (z.GetUtcOffset(d.ToDateTime(new(12, 0))) != before) return d;
        return null;
    }
}
