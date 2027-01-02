namespace LineStop;

public sealed record Tally(int Units, int BadThrough, int NeedlessStops, int Stops, int SecondTries, int NewScrews, double MinutesStill);

/// <summary>Plays a rule over made-up units. Only the counting here looks at the hidden truth.</summary>
public static class Trial
{
    /// <summary>What the line does with one unit. It sees the readings and nothing else.</summary>
    public static Judgement Play(Rule rule, TrialUnit unit, out Retry? used)
    {
        used = null;
        var judged = Formula.Judge(rule, unit.First, 1, 0, false);
        if (judged.Verdict != Verdict.TryAgain) return judged;
        used = rule.NewScrew ? unit.NewScrew : unit.SameScrew;
        return Formula.Judge(rule, used.Shows, 2, judged.TurnSoFar, rule.NewScrew);
    }

    public static Tally Count(Rule rule, IEnumerable<TrialUnit> units)
    {
        int all = 0, through = 0, needless = 0, stops = 0, second = 0, fresh = 0;
        foreach (var unit in units)
        {
            all++;
            var judged = Play(rule, unit, out var used);
            if (used is not null)
            {
                second++;
                if (rule.NewScrew) fresh++;
            }
            if (judged.Verdict == Verdict.Go)
            {
                // A first reading that is bad never passes, so a unit that goes on had a second try.
                if (used is not { SoundAfter: true }) through++;
            }
            else
            {
                stops++;
                if (unit.HoleSound && (unit.SameScrew.SoundAfter || unit.NewScrew.SoundAfter)) needless++;
            }
        }
        var minutes = stops * Model.StopMinutes + (second - fresh) * Model.SecondTryMinutes + fresh * Model.NewScrewMinutes;
        return new(all, through, needless, stops, second, fresh, minutes);
    }
}
