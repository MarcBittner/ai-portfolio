namespace LineStop;

public enum Cause { TriggerEarly, CrookedScrew, WornThread, WrongLength, WasherMissing, DirtOnThread }

/// <summary>What the tool shows after one try. Turn is the turn of this try alone.</summary>
public readonly record struct Reading(decimal? Tightness, decimal? Turn);

/// <summary>What one more try would show, and whether the screw is then truly sound.</summary>
public sealed record Retry(Reading Shows, bool SoundAfter);

/// <summary>One unit of the trial. Everything but the readings is hidden from the formula.</summary>
public sealed record TrialUnit(Cause Cause, bool HoleSound, Reading First, Retry SameScrew, Retry NewScrew);

public static class Generator
{
    public static IReadOnlyList<TrialUnit> Units(int seed, int perCause = Model.UnitsPerCause)
    {
        var random = new Random(seed);
        var units = new List<TrialUnit>();
        foreach (var cause in Enum.GetValues<Cause>())
            for (var i = 0; i < perCause; i++)
                units.Add(One(cause, new Draw(random)));
        return units;
    }

    static TrialUnit One(Cause cause, Draw d)
    {
        switch (cause)
        {
            case Cause.TriggerEarly:
            {
                var first = d.Bad(Model.EarlyTight, Model.EarlyTightSd, Model.EarlyTurn, Model.EarlyTurnSd);
                var again = d.Chance(Model.EarlyAgain);
                var turnSoFar = (double)first.Turn!.Value;
                var same = again
                    ? new Retry(d.Read((double)first.Tightness!.Value + 1, Model.SoundTightSd, 8, 4), false)
                    : new Retry(d.Read(Model.SoundTight, Model.SoundTightSd, Math.Max(2, Model.SoundTurn - turnSoFar), Model.SoundTurnSd), true);
                return new(cause, true, first, same, SoundNew(d));
            }
            case Cause.CrookedScrew:
            {
                var damaged = d.Chance(Model.CrookedDamagesHole);
                var first = d.Bad(Model.CrookedTight, Model.CrookedTightSd, Model.CrookedTurn, Model.CrookedTurnSd);
                var forced = d.Chance(Model.CrookedForced);
                var same = new Retry(d.Read(Model.SoundTight, Model.SoundTightSd,
                    forced ? Model.CrookedForcedTurn : Model.CrookedExtraTurn,
                    forced ? Model.CrookedForcedTurnSd : Model.CrookedExtraTurnSd), false);
                var fresh = damaged
                    ? new Retry(d.Read(Model.CrookedTight, Model.CrookedTightSd, Model.CrookedTurn, Model.CrookedTurnSd), false)
                    : SoundNew(d);
                return new(cause, !damaged, first, same, fresh);
            }
            case Cause.WornThread:
            {
                var first = d.Bad(Model.WornTight, Model.WornTightSd, Model.WornTurn, Model.WornTurnSd);
                var same = new Retry(d.Read((double)first.Tightness!.Value, 0.5, Model.WornExtraTurn, Model.WornExtraTurnSd), false);
                var fresh = new Retry(d.Read(Model.WornNewTight, Model.WornNewTightSd, Model.WornNewTurn, Model.WornNewTurnSd), false);
                return new(cause, false, first, same, fresh);
            }
            case Cause.WrongLength:
            {
                var first = d.Bad(Model.LengthTight, Model.LengthTightSd, Model.LengthTurn, Model.LengthTurnSd);
                var same = new Retry(d.Read(Model.SoundTight, Model.SoundTightSd, Model.LengthExtraTurn, Model.LengthExtraTurnSd), false);
                var fresh = d.Chance(Model.LengthBinAlsoWrong)
                    ? new Retry(d.Read(Model.LengthTight, Model.LengthTightSd, Model.LengthTurn, Model.LengthTurnSd), false)
                    : SoundNew(d);
                return new(cause, true, first, same, fresh);
            }
            case Cause.WasherMissing:
            {
                var first = d.Bad(Model.WasherTight, Model.WasherTightSd, Model.WasherTurn, Model.WasherTurnSd);
                var same = new Retry(d.Read(Model.WasherSecondTight, Model.WasherSecondTightSd, Model.WasherExtraTurn, Model.WasherExtraTurnSd), false);
                var fresh = d.Chance(Model.WasherNoticed)
                    ? SoundNew(d)
                    : new Retry(d.Read(Model.WasherSecondTight, Model.WasherSecondTightSd, Model.WasherTurn, Model.WasherTurnSd), false);
                return new(cause, true, first, same, fresh);
            }
            case Cause.DirtOnThread:
            {
                var first = d.Bad(Model.DirtTight, Model.DirtTightSd, Model.DirtTurn, Model.DirtTurnSd);
                var turnSoFar = (double)first.Turn!.Value;
                var same = d.Chance(Model.DirtClearsSameScrew)
                    ? new Retry(d.Read(Model.SoundTight, Model.SoundTightSd, Math.Max(2, Model.SoundTurn - turnSoFar), Model.SoundTurnSd), true)
                    : new Retry(d.Read(Model.DirtStuckTight, Model.DirtStuckTightSd, Model.DirtStuckTurn, Model.DirtStuckTurnSd), false);
                var fresh = d.Chance(Model.DirtClearsNewScrew)
                    ? SoundNew(d)
                    : new Retry(d.Read(Model.DirtTight, Model.DirtTightSd, Model.DirtTurn, Model.DirtTurnSd), false);
                return new(cause, true, first, same, fresh);
            }
            default:
                throw new ArgumentOutOfRangeException(nameof(cause));
        }
    }

    static Retry SoundNew(Draw d) => new(d.Read(Model.SoundTight, Model.SoundTightSd, Model.SoundTurn, Model.SoundTurnSd), true);

    sealed class Draw(Random random)
    {
        public bool Chance(double p) => random.NextDouble() < p;

        double Normal(double mean, double sd) =>
            mean + sd * Math.Sqrt(-2 * Math.Log(1 - random.NextDouble())) * Math.Cos(2 * Math.PI * random.NextDouble());

        public Reading Read(double tight, double tightSd, double turn, double turnSd) => new(
            Math.Round((decimal)Math.Max(0.1, Normal(tight, tightSd)), 1),
            Math.Round((decimal)Math.Max(0, Normal(turn, turnSd)), 0));

        /// <summary>A first reading outside the limits: the trial starts where a reading is already bad.</summary>
        public Reading Bad(double tight, double tightSd, double turn, double turnSd)
        {
            Reading r;
            do r = Read(tight, tightSd, turn, turnSd);
            while (r.Tightness is >= Model.TightMin and <= Model.TightMax && r.Turn is >= Model.TurnMin and <= Model.TurnMax);
            return r;
        }
    }
}
