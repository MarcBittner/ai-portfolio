using System.Globalization;

namespace HindsightCheck;

public static class Verdict
{
    public const string Ok = "ok";
    public const string FutureRun = "future_run";
    public const string FutureRevision = "future_revision";
    public const string Stale = "stale";
    public const string Unproven = "unproven";
}

/// <summary>One stored version of one run, seen from one row: what it said and when it became known.</summary>
public sealed record Version(DateTime Init, int Revision, DateTime KnownAt, double Value);

public sealed record Ruling(string Verdict, string Why, int GapMinutes = 0);

public static class Judge
{
    /// <summary>Exports are often rounded to one decimal.</summary>
    public const double Tolerance = 0.05 + 1e-6;

    public static Ruling Rule(DateTime decision, DateTime claimedInit, double claimedValue,
        IReadOnlyList<Version> claimed, Version? honest)
    {
        var run = Text.Run(claimedInit);
        if (claimed.Count == 0 && claimedInit > decision)
        {
            var gap = Minutes(claimedInit - decision);
            return new(Verdict.FutureRun, $"The {run} run started {Text.Span(gap)} after the decision, so nobody could have it.", gap);
        }
        if (claimed.Count == 0)
            return new(Verdict.Unproven, $"No stored file of the {run} run covers this hour, so nothing shows when it was known.");

        var inTime = claimed.Where(v => v.KnownAt <= decision).OrderBy(v => v.KnownAt).ThenBy(v => v.Revision).ToList();
        if (inTime.Count == 0)
        {
            var first = claimed.Min(v => v.KnownAt);
            var gap = Minutes(first - decision);
            return new(Verdict.FutureRun, $"The {run} run became known {Text.Span(gap)} after the decision.", gap);
        }

        var active = inTime[^1];
        if (Same(active.Value, claimedValue))
            return honest is not null && honest.Init > claimedInit
                ? new(Verdict.Stale, $"The {Text.Run(honest.Init)} run was already in and was ignored.")
                : new(Verdict.Ok, $"The {run} run was the newest one known at that moment.");

        if (inTime.Any(v => Same(v.Value, claimedValue)))
            return new(Verdict.Stale, $"Version {active.Revision} of the {run} run was already in; the row uses an older one.");

        var later = claimed.Where(v => v.KnownAt > decision && Same(v.Value, claimedValue)).MinBy(v => v.KnownAt);
        if (later is not null)
        {
            var gap = Minutes(later.KnownAt - decision);
            return new(Verdict.FutureRevision,
                $"The value is version {later.Revision} of the {run} run, known {Text.Span(gap)} after the decision. " +
                $"At that moment the run said {Text.Num(active.Value)}.", gap);
        }

        var stored = string.Join(", ", claimed.OrderBy(v => v.Revision).Select(v => Text.Num(v.Value)));
        return new(Verdict.Unproven, $"{Text.Num(claimedValue)} matches no stored version of the {run} run ({stored}).");
    }

    public static bool Same(double a, double b) => Math.Abs(a - b) <= Tolerance;
    static int Minutes(TimeSpan t) => (int)Math.Ceiling(t.TotalMinutes);
}

public static class Text
{
    public static string Run(DateTime init) => init.ToString("d MMM HH'Z'", CultureInfo.InvariantCulture);
    public static string Num(double v) => v.ToString("0.00", CultureInfo.InvariantCulture);
    public static string Span(int minutes) => minutes switch
    {
        < 60 => $"{minutes} min",
        < 2880 => minutes % 60 == 0 ? $"{minutes / 60} h" : $"{minutes / 60} h {minutes % 60} min",
        _ => $"{minutes / 1440} days",
    };
}
