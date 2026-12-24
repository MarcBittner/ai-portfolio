namespace RotaDesk;

/// <summary>Visitors can send any plan. Limits keep one solve small enough for a shared machine.</summary>
public static class Validate
{
    public const int MaxPeople = 14, MaxApps = 12, MaxWeeks = 6;

    public static List<string> Plan(Plan? p)
    {
        var e = new List<string>();
        if (p?.Team is null || p.Apps is null || p.Rota is null || p.HandoverTime is null || p.HandoverZone is null || p.DeskZone is null) return ["The plan is incomplete."];
        if (p.Team.Any(x => x?.Name is null || x.Zone is null || x.CanFix is null || x.Learning is null || x.ReadyFromWeek is null || x.Window is null || x.Away is null || x.Away.Any(a => a is null)
                || x.CanFix.Concat(x.Learning).Any(a => a is null))
            || p.Apps.Any(x => x?.Name is null || x.Client is null) || p.Rota.Any(r => r?.Day is null || r.Night is null)) return ["The plan has an empty field where a value is needed."];
        if (p.Start.Year is < 2020 or > 2100) e.Add("The start date must be between 2020 and 2100.");
        else if (p.Start.DayOfWeek != DayOfWeek.Monday) e.Add("The plan must start on a Monday.");
        if (p.Weeks is < 1 or > MaxWeeks) e.Add($"A plan covers 1 to {MaxWeeks} weeks.");
        if (p.LockedWeeks < 0 || p.LockedWeeks >= Math.Max(1, p.Weeks)) e.Add("At least one week must be left to plan.");
        if (!Clock.TryTime(p.HandoverTime, out _)) e.Add("The handover time must look like 08:00.");
        if (!Clock.KnownZone(p.HandoverZone) || !Clock.KnownZone(p.DeskZone)) e.Add("The handover time zone is not known.");
        if (p.Team.Count is < 1 or > MaxPeople) e.Add($"A team has 1 to {MaxPeople} engineers.");
        if (p.Apps.Count is < 1 or > MaxApps) e.Add($"There must be 1 to {MaxApps} applications.");
        if (!Number(p.Budget, 10_000_000)) e.Add("The budget must be a number from 0.");
        foreach (var g in p.Team.GroupBy(x => x.Name).Where(g => g.Count() > 1)) e.Add($"{g.Key} is in the team twice.");
        foreach (var g in p.Apps.GroupBy(x => x.Name).Where(g => g.Count() > 1)) e.Add($"{g.Key} is in the agreements twice.");
        var apps = p.Apps.Select(a => a.Name).ToHashSet();
        foreach (var a in p.Apps)
        {
            if (!Name(a.Name)) e.Add("Every application needs a name of up to 60 characters.");
            if (a.ResponseMinutes is not (0 or 15 or 60)) e.Add($"{a.Name}: response must be 15, 60 or business hours.");
            if (!Number(a.DayCalls, 100) || !Number(a.NightCalls, 100) || !Number(a.HoursPerCall, 24)) e.Add($"{a.Name}: calls and hours must be numbers from 0.");
        }
        foreach (var x in p.Team)
        {
            if (!Name(x.Name)) e.Add("Every engineer needs a name of up to 60 characters.");
            if (x.Employment is not ("employee" or "contractor")) e.Add($"{x.Name}: employment must be employee or contractor.");
            if (!Clock.KnownZone(x.Zone)) e.Add($"{x.Name}: time zone \"{Short(x.Zone)}\" is not known. Use a name such as America/Toronto or Asia/Kolkata.");
            if (x.Window != "any" && Clock.Window(x.Window) is null) e.Add($"{x.Name}: allowed hours must be \"any\" or look like 06:00-22:00.");
            foreach (var a in x.CanFix.Concat(x.Learning).Concat(x.ReadyFromWeek.Keys).Distinct().Where(a => !apps.Contains(a))) e.Add($"{x.Name}: {Short(a)} is not in the agreements.");
            if (x.MaxWeeks is < 0 or > MaxWeeks || x.MaxNightWeeks is < 0 or > MaxWeeks) e.Add($"{x.Name}: weeks on call must be 0 to {MaxWeeks}.");
            if (new[] { x.HoursLimit, x.SupportHours, x.ProjectHours, x.LoadBefore }.Any(v => !Number(v, 500)) || !Number(x.StandbyPerWeek, 100_000) || !Number(x.HourlyRate, 10_000))
                e.Add($"{x.Name}: hours (up to 500) and rates must be numbers from 0.");
            if (x.Away.Count > 20 || x.Away.Any(a => a.To < a.From)) e.Add($"{x.Name}: leave must end on or after the day it starts.");
        }
        if (p.Rota.Count != p.Weeks) e.Add("The rota does not have one row for each week.");
        var names = p.Team.Select(x => x.Name).ToHashSet();
        foreach (var n in p.Rota.SelectMany(r => new[] { r.Day.Primary, r.Day.Secondary, r.Night.Primary, r.Night.Secondary }).Where(n => n != null && !names.Contains(n)).Distinct())
            e.Add($"{Short(n!)} is on the rota but not in the team.");
        return [.. e.Distinct().Take(12)];
    }

    static bool Name(string s) => s.Trim().Length is > 0 and <= 60;
    static bool Number(double v, double max) => double.IsFinite(v) && v >= 0 && v <= max;
    public static string Short(string s) => s.Length > 40 ? s[..40] + "..." : s;
}
