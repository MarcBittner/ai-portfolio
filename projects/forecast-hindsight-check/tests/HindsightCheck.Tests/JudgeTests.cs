using HindsightCheck;
using Xunit;

namespace HindsightCheck.Tests;

// Worked by hand on one day. The 00Z run arrived at 03:10 and said 7.0. The 06Z run arrived at 09:20
// and said 8.0; the source corrected it at 15:00 to 8.6.
public class JudgeTests
{
    static DateTime At(int hour, int minute = 0) => new(2026, 3, 4, hour, minute, 0, DateTimeKind.Utc);
    static readonly Version Midnight = new(At(0), 1, At(3, 10), 7.0);
    static readonly Version Six = new(At(6), 1, At(9, 20), 8.0);
    static readonly Version SixCorrected = new(At(6), 2, At(15), 8.6);

    [Fact]
    public void A_run_that_arrived_after_the_decision_is_a_leak()
    {
        var r = Judge.Rule(At(9), At(6), 8.0, [Six, SixCorrected], Midnight);
        Assert.Equal((Verdict.FutureRun, 20), (r.Verdict, r.GapMinutes));
    }

    [Fact]
    public void The_newest_run_in_store_is_fine() =>
        Assert.Equal(Verdict.Ok, Judge.Rule(At(9), At(0), 7.0, [Midnight], Midnight).Verdict);

    [Fact]
    public void A_run_that_arrives_on_the_minute_counts_as_known() =>
        Assert.Equal(Verdict.Ok, Judge.Rule(At(9, 20), At(6), 8.0, [Six, SixCorrected], Six).Verdict);

    [Fact]
    public void An_older_run_when_a_newer_one_was_in_is_stale_not_a_leak() =>
        Assert.Equal(Verdict.Stale, Judge.Rule(At(10), At(0), 7.0, [Midnight], Six).Verdict);

    [Fact]
    public void A_corrected_value_used_before_the_correction_is_a_leak()
    {
        var r = Judge.Rule(At(10), At(6), 8.6, [Six, SixCorrected], Six);
        Assert.Equal((Verdict.FutureRevision, 300), (r.Verdict, r.GapMinutes));
    }

    [Fact]
    public void The_first_version_stays_right_after_a_later_correction() =>
        Assert.Equal(Verdict.Ok, Judge.Rule(At(10), At(6), 8.0, [Six, SixCorrected], Six).Verdict);

    [Fact]
    public void The_first_version_is_stale_once_the_correction_is_in() =>
        Assert.Equal(Verdict.Stale, Judge.Rule(At(16), At(6), 8.0, [Six, SixCorrected], SixCorrected).Verdict);

    [Fact]
    public void A_value_no_version_ever_had_cannot_be_proved()
    {
        var r = Judge.Rule(At(10), At(6), 8.3, [Six, SixCorrected], Six);
        Assert.Equal(Verdict.Unproven, r.Verdict);
        Assert.Contains("8.00", r.Why);
    }

    [Fact]
    public void A_run_we_never_stored_cannot_be_proved() =>
        Assert.Equal(Verdict.Unproven, Judge.Rule(At(13), At(12), 8.0, [], Six).Verdict);

    [Fact]
    public void A_run_that_started_after_the_decision_is_a_leak_even_if_we_never_stored_it()
    {
        var r = Judge.Rule(At(9), At(12), 8.0, [], Midnight);
        Assert.Equal((Verdict.FutureRun, 180), (r.Verdict, r.GapMinutes));
        Assert.Contains("started 3 h after the decision", r.Why);
    }
}
