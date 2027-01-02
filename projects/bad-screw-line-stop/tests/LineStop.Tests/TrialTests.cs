using LineStop;

public class TrialTests
{
    static readonly Rule A = new("A", 1, 1, false, 9, 11, 40, 80);
    static readonly Rule B = A with { Choice = "B", MaxTries = 2 };
    static readonly Rule C = B with { Choice = "C", NewScrew = true };
    static IReadOnlyList<TrialUnit> Units => Generator.Units(Model.DevSeed);

    [Fact]
    public void The_240_give_the_same_result_twice() =>
        Assert.All(new[] { A, B, C }, r => Assert.Equal(Trial.Count(r, Units), Trial.Count(r, Generator.Units(Model.DevSeed))));

    [Fact]
    public void The_formula_never_reads_the_hidden_truth()
    {
        var lied = Units.Select(u => u with
        {
            Cause = Cause.TriggerEarly,
            HoleSound = !u.HoleSound,
            SameScrew = u.SameScrew with { SoundAfter = !u.SameScrew.SoundAfter },
            NewScrew = u.NewScrew with { SoundAfter = !u.NewScrew.SoundAfter },
        }).ToList();
        foreach (var rule in new[] { A, B, C })
            Assert.Equal(Units.Select(u => Trial.Play(rule, u, out _)), lied.Select(u => Trial.Play(rule, u, out _)));
    }

    [Fact]
    public void A_stop_is_needless_only_if_the_hole_was_sound_and_one_more_try_would_have_made_a_sound_screw()
    {
        var early = new TrialUnit(Cause.TriggerEarly, true, new(6.1m, 22), new(new(10.1m, 25), true), new(new(10.2m, 61), true));
        var worn = new TrialUnit(Cause.WornThread, false, new(5m, 120), new(new(5m, 40), false), new(new(10m, 60), false));
        Assert.Equal((0, 1, 1), Summary(A, early));
        Assert.Equal((0, 0, 1), Summary(A, worn));
        Assert.Equal((0, 0, 0), Summary(B, early));
        Assert.Equal((1, 0, 0), Summary(C, worn));

        static (int, int, int) Summary(Rule r, TrialUnit u)
        {
            var t = Trial.Count(r, [u]);
            return (t.BadThrough, t.NeedlessStops, t.Stops);
        }
    }

    [Fact]
    public void Standing_time_is_stops_and_extra_tries()
    {
        var t = Trial.Count(C, Units);
        Assert.Equal(t.NewScrews, t.SecondTries);
        Assert.Equal(t.Stops * Model.StopMinutes + t.NewScrews * Model.NewScrewMinutes, t.MinutesStill, 6);
    }
}
