namespace LineStop;

/// <summary>
/// The made-up small model of one screw. Every number of scatter and of each cause's effect is a
/// named line here, chosen once before the formula was written and not tuned afterwards.
/// </summary>
public static class Model
{
    // The made-up specification of the joint. The generator needs it to pick units whose first reading is bad.
    public const decimal TightMin = 9m, TightMax = 11m, TurnMin = 40m, TurnMax = 80m;

    public const int UnitsPerCause = 40;
    // The tests use this seed; the page uses the other one, so no figure shown was looked at while writing code.
    public const int DevSeed = 1, PageSeed = 2;

    // A good joint finished normally: middle of both windows.
    public const double SoundTight = 10.0, SoundTightSd = 0.45;
    public const double SoundTurn = 60, SoundTurnSd = 8;

    // Trigger released early: the screw is on its way and not yet tight.
    public const double EarlyTight = 6.2, EarlyTightSd = 1.4;
    public const double EarlyTurn = 24, EarlyTurnSd = 8;
    // The worker sometimes lets go early a second time.
    public const double EarlyAgain = 0.08;

    // Crooked start: the screw binds, so tightness comes after little turning.
    public const double CrookedTight = 9.6, CrookedTightSd = 0.9;
    public const double CrookedTurn = 20, CrookedTurnSd = 7;
    // Forcing it a second time sometimes turns it far enough to look right.
    public const double CrookedForced = 0.15, CrookedForcedTurn = 28, CrookedForcedTurnSd = 7;
    public const double CrookedExtraTurn = 4, CrookedExtraTurnSd = 3;
    // Share of crooked starts that cut the thread in the housing, so that no new screw can be sound.
    public const double CrookedDamagesHole = 0.25;

    // Worn thread in the housing: the screw spins and never gets properly tight.
    public const double WornTight = 5.5, WornTightSd = 1.5;
    public const double WornTurn = 115, WornTurnSd = 22;
    public const double WornExtraTurn = 40, WornExtraTurnSd = 12;
    // A new screw in a worn hole sometimes bites enough to read inside both windows.
    public const double WornNewTight = 7.8, WornNewTightSd = 1.1;
    public const double WornNewTurn = 72, WornNewTurnSd = 12;

    // Wrong screw length: it hits the bottom of the hole after little turning.
    public const double LengthTight = 9.8, LengthTightSd = 0.8;
    public const double LengthTurn = 26, LengthTurnSd = 7;
    public const double LengthExtraTurn = 7, LengthExtraTurnSd = 5;
    // Share of cases where the bin holds the wrong length too, so the new screw is wrong again.
    public const double LengthBinAlsoWrong = 0.25;

    // Washer missing: the head sinks into the softer housing, so tightness builds slowly over more turning.
    public const double WasherTight = 8.4, WasherTightSd = 0.7;
    public const double WasherTurn = 76, WasherTurnSd = 10;
    public const double WasherSecondTight = 9.4, WasherSecondTightSd = 0.5;
    public const double WasherExtraTurn = 9, WasherExtraTurnSd = 4;
    // Share of cases where the worker sees the missing washer while changing the screw and fits one.
    public const double WasherNoticed = 0.5;

    // Dirt on the thread: friction reads as tightness before the screw is home.
    public const double DirtTight = 8.0, DirtTightSd = 1.2;
    public const double DirtTurn = 30, DirtTurnSd = 9;
    // Share where more turning pushes the dirt out; higher when the screw is taken out and changed.
    public const double DirtClearsSameScrew = 0.4, DirtClearsNewScrew = 0.8;
    public const double DirtStuckTight = 9.3, DirtStuckTightSd = 0.9;
    public const double DirtStuckTurn = 9, DirtStuckTurnSd = 6;

    // Made-up times, only for "line stood still".
    public const double StopMinutes = 6.0;       // call the supervisor, look, decide, repair
    public const double SecondTryMinutes = 0.2;  // pull the trigger again
    public const double NewScrewMinutes = 1.5;   // take the screw out, fetch one, start it
}
