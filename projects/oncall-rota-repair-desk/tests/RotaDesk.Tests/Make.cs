using RotaDesk;

namespace RotaDesk.Tests;

/// <summary>Small teams whose right answer was worked out on paper.</summary>
public static class Make
{
    public const string Toronto = "America/Toronto", India = "Asia/Kolkata";

    public static Engineer Person(string name, string zone, string[] fixes, int maxWeeks = 2, string window = "any") => new()
    {
        Name = name, Zone = zone, CanFix = [.. fixes], MaxWeeks = maxWeeks, Window = window,
        MaxNightWeeks = window == "any" ? 1 : 0, StandbyPerWeek = 100, HourlyRate = 50, HoursLimit = 160,
    };

    public static App App(string name, int minutes, double day = 1, double night = 1, double hours = 2) =>
        new() { Name = name, Client = name + " Ltd", ResponseMinutes = minutes, DayCalls = day, NightCalls = night, HoursPerCall = hours };

    /// <summary>Four in Toronto for days, four in India for nights, two weeks each, everyone knows everything.</summary>
    public static Plan Even(int weeks = 4) => new()
    {
        Start = new(2027, 2, 1), Weeks = weeks, Budget = 100000,
        Apps = [App("Billing", 15)],
        Team = [.. new[] { "A", "B", "C", "D" }.Select(n => Person(n, Toronto, ["Billing"])),
                .. new[] { "P", "Q", "R", "S" }.Select(n => Person(n, India, ["Billing"], window: "06:00-22:00"))],
        Rota = [.. Enumerable.Range(0, weeks).Select(w => w % 2 == 0
            ? new RotaWeek(new("A", "B"), new("P", "Q")) : new RotaWeek(new("C", "D"), new("R", "S")))],
    };

    public static Plan Change(this Plan p, string name, Func<Engineer, Engineer> f) =>
        p with { Team = [.. p.Team.Select(e => e.Name == name ? f(e) : e)] };

    public static Plan Seat(this Plan p, int week, int band, int role, string? name) =>
        p with { Rota = [.. p.Rota.Select((r, i) => i == week ? r.With(band, r[band].With(role, name)) : r)] };
}
