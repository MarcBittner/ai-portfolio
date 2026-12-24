using RotaDesk;
using Xunit;

namespace RotaDesk.Tests;

public class CheckerTests
{
    static string[] Codes(Plan p) => [.. Checker.Check(p).Findings.Select(f => f.Code)];

    [Fact]
    public void A_sound_rota_has_nothing_to_report()
    {
        var r = Checker.Check(Make.Even());
        Assert.Empty(r.Findings);
        // A: 2 weeks standby at 100, and as primary 2 weeks x 1 call x 2 h at 50.
        Assert.Equal(400, r.People.Single(x => x.Name == "A").Cost);
        Assert.Equal(4, r.People.Single(x => x.Name == "A").CallHours);
        // B is backup: 200 standby, no calls. Four primaries at 400 and four backups at 200.
        Assert.Equal(2400, r.Cost);
        // Load: 4 h for each week carried, plus the call hours.
        Assert.Equal(12, r.People.Single(x => x.Name == "A").Load);
        Assert.Equal(8, r.People.Single(x => x.Name == "B").Load);
    }

    [Fact]
    public void Fifteen_minutes_needs_the_primary_and_sixty_accepts_the_backup()
    {
        var p = Make.Even().Change("A", e => e with { CanFix = [] });
        var f = Checker.Check(p);
        Assert.Equal(["RESPONSE", "RESPONSE"], f.Findings.Select(x => x.Code));
        Assert.Equal(2, f.Holes);
        Assert.Empty(Codes(p with { Apps = [Make.App("Billing", 60)] }));
        // The backup takes the calls the primary cannot.
        var sixty = Checker.Check(p with { Apps = [Make.App("Billing", 60)] });
        Assert.Equal(4, sixty.People.Single(x => x.Name == "B").CallHours);
    }

    [Fact]
    public void Nobody_who_can_fix_it_is_a_hole_even_when_both_seats_are_filled()
    {
        var p = Make.Even().Change("A", e => e with { CanFix = [] }).Change("B", e => e with { CanFix = [] });
        Assert.Equal(["NOBODY", "NOBODY"], Codes(p));
        Assert.Empty(Codes(p with { Apps = [Make.App("Billing", 0)] }));
    }

    [Fact]
    public void Clock_breach_after_the_us_change_is_one_finding_for_three_weeks()
    {
        var f = Assert.Single(Checker.Check(Make.Even() with { Start = new(2027, 3, 1) }).Findings);
        Assert.Equal("CLOCK", f.Code);
        Assert.Equal([1, 2, 3], f.Seats.Select(s => s.Week).Distinct());
        Assert.Contains("05:30 to 17:30 in India", f.Title);
        Assert.Contains("14 March", f.Detail);
    }

    [Fact]
    public void Rest_weeks_nights_leave_and_double_booking_are_each_named()
    {
        Assert.Equal(["REST"], Codes(Make.Even(2).Seat(1, 0, 0, "A").Seat(0, 0, 1, "C")));
        Assert.Equal(["REST"], Codes(Make.Even(1).Change("A", e => e with { OnCallWeekBefore = true })));
        Assert.Equal(["WEEKS"], Codes(Make.Even().Change("A", e => e with { MaxWeeks = 1 })));
        Assert.Equal(["AWAY"], Codes(Make.Even(1).Change("A", e => e with { Away = [new(new(2027, 2, 3), new(2027, 2, 3))] })));
        Assert.Equal(["TWICE"], Codes(Make.Even(1).Seat(0, 0, 1, "A")));
        Assert.Empty(Codes(Make.Even(1).Seat(0, 1, 0, "C")));
        Assert.Contains("NIGHTS", Codes(Make.Even(3).Seat(0, 1, 0, "C").Seat(2, 1, 0, "C").Seat(1, 0, 0, "B").Seat(0, 0, 1, "D")));
    }

    [Fact]
    public void Contract_hours_count_support_project_and_call_hours_together()
    {
        // P carries 4 call hours over the plan. 96 + 60 + 4 = 160 fits; one hour more does not.
        var fits = Make.Even().Change("P", e => e with { SupportHours = 96, ProjectHours = 60 });
        Assert.Empty(Codes(fits));
        var f = Assert.Single(Checker.Check(fits.Change("P", e => e with { ProjectHours = 61 })).Findings);
        Assert.Equal("HOURS", f.Code);
        Assert.Contains("1 h over", f.Title);
    }

    [Fact]
    public void Training_counts_only_from_the_week_it_is_finished()
    {
        var p = Make.Even().Change("A", e => e with { CanFix = [], ReadyFromWeek = new() { ["Billing"] = 3 } });
        var f = Assert.Single(Checker.Check(p).Findings);
        Assert.Equal(0, f.Seats[0].Week);
    }

    [Fact]
    public void An_empty_backup_seat_is_reported_but_is_not_a_broken_promise()
    {
        var r = Checker.Check(Make.Even(1).Seat(0, 0, 1, null));
        Assert.Equal(["EMPTY"], r.Findings.Select(f => f.Code));
        Assert.Equal((0, 1), (r.Holes, r.EmptySeats));
    }

    [Fact]
    public void Different_contracts_in_one_place_are_reported_with_their_own_hours()
    {
        var p = Make.Even(1).Change("P", e => e with { Window = "07:00-22:00" }).Change("Q", e => e with { Window = "08:00-20:00" });
        var f = Checker.Check(p).Findings;
        Assert.Equal(["CLOCK", "CLOCK"], f.Select(x => x.Code));
        Assert.Contains(f, x => x.Detail.StartsWith("P may work 07:00 to 22:00"));
        Assert.Contains(f, x => x.Detail.StartsWith("Q may work 08:00 to 20:00"));
    }

    [Fact]
    public void The_clock_change_is_not_blamed_for_a_shift_that_was_wrong_from_the_first_day()
    {
        var p = Make.Even() with { Start = new(2027, 3, 1) };
        foreach (var n in new[] { "P", "Q", "R", "S" }) p = p.Change(n, e => e with { Window = "08:00-20:00" });
        Assert.DoesNotContain("clocks change", Assert.Single(Checker.Check(p).Findings).Detail);
    }
}
