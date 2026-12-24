using RotaDesk;
using Xunit;

namespace RotaDesk.Tests;

/// <summary>US clocks go forward on Sunday 14 March 2027. India has no daylight saving.</summary>
public class ClockTests
{
    static Plan March => Make.Even() with { Start = new(2027, 3, 1) };
    static string At(DateTimeOffset t, string zone) =>
        TimeZoneInfo.ConvertTime(t, TimeZoneInfo.FindSystemTimeZoneById(zone)).ToString("ddd HH:mm");

    [Fact]
    public void Night_starts_at_0630_in_india_before_the_change_and_0530_after()
    {
        Assert.Equal("Tue 06:30", At(Clock.Shifts(March, 0, 1)[0].Start, Make.India));
        Assert.Equal("Tue 18:30", At(Clock.Shifts(March, 0, 1)[0].End, Make.India));
        Assert.Equal("Tue 05:30", At(Clock.Shifts(March, 2, 1)[0].Start, Make.India));
    }

    [Fact]
    public void The_last_night_of_week_two_is_already_on_the_new_clock()
    {
        var nights = Clock.Shifts(March, 1, 1);
        Assert.Equal("Sun 06:30", At(nights[5].Start, Make.India));
        Assert.Equal(11, (nights[5].End - nights[5].Start).TotalHours);
        Assert.Equal("Mon 05:30", At(nights[6].Start, Make.India));
    }

    [Fact]
    public void Holding_the_handover_on_india_time_moves_the_toronto_side_instead()
    {
        var p = March with { HandoverZone = Make.India, HandoverTime = "18:30" };
        Assert.Equal("Mon 08:00", At(Clock.Shifts(p, 0, 0)[0].Start, Make.Toronto));
        Assert.Equal("Mon 09:00", At(Clock.Shifts(p, 2, 0)[0].Start, Make.Toronto));
        Assert.Equal("Tue 06:30", At(Clock.Shifts(p, 2, 1)[0].Start, Make.India));
    }

    [Theory]
    [InlineData("06:00-22:00", true)]
    [InlineData("06:30-18:30", true)]
    [InlineData("07:00-22:00", false)]
    [InlineData("06:00-18:00", false)]
    [InlineData("any", true)]
    public void Contract_hours_are_read_on_the_persons_own_clock(string window, bool inside) =>
        Assert.Equal(inside, Clock.InWindow(Clock.Shifts(March, 0, 1)[0], Make.India, window));

    [Fact]
    public void Leave_on_monday_8_march_hits_the_last_night_of_week_one_in_india_only()
    {
        var leave = new List<Away> { new(new(2027, 3, 8), new(2027, 3, 8)) };
        var p = March.Change("P", e => e with { Away = leave }).Change("A", e => e with { Away = leave });
        Assert.True(Clock.IsAway(p, p.Team[4], 0, 1));
        Assert.False(Clock.IsAway(p, p.Team[0], 0, 0));
        Assert.True(Clock.IsAway(p, p.Team[0], 1, 0));
    }

    [Fact]
    public void Night_means_the_persons_night()
    {
        Assert.True(Clock.IsNight(March, March.Team[0], 0, 1));
        Assert.False(Clock.IsNight(March, March.Team[4], 0, 1));
        Assert.True(Clock.IsNight(March, March.Team[4], 0, 0));
    }
}
