namespace SliceCutover.Domain;

public sealed record TrafficRequest(int Student, decimal Credits, string Status, string Kind);

public static class Traffic
{
    public static readonly string[] Kinds = ["Full-time", "Part-time", "Below minimum", "Correction", "Withdrawal"];

    // First certification of the term for each of the 24 sample students, then what followed: student:credits, W for a withdrawal.
    const string First = "12 15 7 12 6 12 9 2 12 5 14 12 11 12 1 12 8 13 12 4 12 2 10 12";
    const string Corrections = "0:9 3:12 5:6 7:3 9:12 12:12 14:12 16:9 19:6 21:12 1:12 10:6 17:9 20:12 22:12 4:12";
    const string Withdrawals = "2:W 6:W 8:W 11:W 13:W 15:W 18:W 23:W";
    const string WeekOnly = "2:12 6:12";

    public static IReadOnlyList<TrafficRequest> Named(string name)
    {
        var rest = name switch
        {
            "full-term" => Corrections + " " + Withdrawals,
            "ordinary-week" => Corrections + " " + WeekOnly,
            _ => throw new InputError("Choose the full term or an ordinary week."),
        };
        var first = First.Split(' ').Select((c, i) => new TrafficRequest(i, decimal.Parse(c), "C", KindOf(decimal.Parse(c), "C", false)));
        var later = rest.Split(' ').Select(item => item.Split(':')).Select(p => p[1] == "W"
            ? new TrafficRequest(int.Parse(p[0]), 0, "W", KindOf(0, "W", true))
            : new TrafficRequest(int.Parse(p[0]), decimal.Parse(p[1]), "C", KindOf(decimal.Parse(p[1]), "C", true)));
        return [.. first, .. later];
    }

    public static string KindOf(decimal credits, string status, bool certifiedBefore)
        => status == "W" ? "Withdrawal" : certifiedBefore ? "Correction"
            : credits >= Award.FullTime ? "Full-time" : credits < Award.Minimum ? "Below minimum" : "Part-time";
}

public sealed record Comparison(string StudentId, string Kind, decimal Annual, decimal Credits, string Status, decimal Old, decimal New, string Cause);

public sealed record KindCount(string Kind, int Count);

public sealed record Difference(string Cause, string Title, string Why, int Count, decimal PaidMore, bool Accepted, IReadOnlyList<Comparison> Samples);

public sealed record Evidence(string Traffic, int Compared, int Matched, IReadOnlyList<Difference> Differences, IReadOnlyList<KindCount> Kinds, string AcceptedUnder)
{
    public const int MaxShown = 12;

    static readonly Dictionary<string, (string Title, string Why)> Causes = new()
    {
        ["arithmetic"] = ("the old program cuts decimals on part-time awards",
            "Both pay half the yearly award times credits / 12. The old program keeps credits / 12 with three decimals and cuts the result. The new service rounds once, at the end."),
        ["copy-behind"] = ("the new database has an older row",
            "Not a fault in the code. The student's row changed in DB2 and the change has not arrived yet."),
        ["unexplained"] = ("no known cause", "Neither the arithmetic nor a late copy explains it. Somebody has to look."),
    };

    public static Comparison Compare(string studentId, string kind, decimal credits, string status, (decimal Annual, long Version) old, (decimal Annual, long Version) @new, Arithmetic rule)
    {
        var a = Award.TermAmount(old.Annual, credits, status, Domain.Arithmetic.LikeOldProgram);
        var b = Award.TermAmount(@new.Annual, credits, status, rule);
        var cause = a == b ? "" : old.Version != @new.Version ? "copy-behind"
            : Award.TermAmount(@new.Annual, credits, status, Domain.Arithmetic.LikeOldProgram) == a ? "arithmetic" : "unexplained";
        return new(studentId, kind, old.Annual, credits, status, a, b, cause);
    }

    public static Evidence From(string traffic, IReadOnlyList<Comparison> all, string acceptedUnder)
        => new(traffic, all.Count, all.Count(c => c.Cause == ""),
            [.. all.Where(c => c.Cause != "").GroupBy(c => c.Cause).OrderBy(g => g.Key).Select(g => new Difference(g.Key, Causes[g.Key].Title, Causes[g.Key].Why,
                g.Count(), g.Sum(c => c.New - c.Old), g.Key == "arithmetic" && acceptedUnder != "", [.. g.Take(MaxShown)]))],
            [.. Domain.Traffic.Kinds.Select(k => new KindCount(k, all.Count(c => c.Kind == k)))], acceptedUnder);
}
