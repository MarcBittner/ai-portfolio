namespace SliceCutover.Domain;

public enum Arithmetic { Exact, LikeOldProgram }

public static class Award
{
    public const decimal FullTime = 12, Minimum = 3;

    public static decimal TermAmount(decimal annual, decimal credits, string status, Arithmetic arithmetic)
    {
        if (status != "C" || credits < Minimum) return 0;
        var exact = arithmetic == Arithmetic.Exact;
        if (credits >= FullTime) return exact ? Cents(annual / 2) : Cut(annual / 2, 2);
        // The old program keeps credits/12 in a field with three decimals and moves the result without rounding.
        return exact ? Cents(annual / 2 * credits / FullTime) : Cut(Cut(annual / 2, 2) * Cut(credits / FullTime, 3), 2);
    }

    static decimal Cents(decimal v) => Math.Round(v, 2, MidpointRounding.AwayFromZero);

    static decimal Cut(decimal v, int decimals) => Math.Round(v, decimals, MidpointRounding.ToZero);
}
