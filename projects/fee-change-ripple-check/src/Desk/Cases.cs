using FeeChange.AccountService;

namespace FeeChange.Desk;

public enum Waiver { None, Balance, Youth, Student }

/// <summary>One made-up account and what the request says should happen to it.</summary>
public sealed record TestCase(
    int No, string Title, int BalanceCents, Holder[] Holders, DateOnly FeeDate, Waiver Expected, bool OpenedAfter = false)
{
    public string Number => $"00001000{No:D2}";
    public string LongNumber => $"10000100{No:D4}";
}

public static class Cases
{
    private const int Low = 20_000;

    private static DateOnly Day(int y, int m, int d) => new(y, m, d);
    private static readonly DateOnly January = Day(2027, 1, 31);

    public static readonly IReadOnlyList<TestCase> All =
    [
        new(1, "Student, age 22", Low, [new(1, Day(2004, 5, 10), true)], January, Waiver.Student),
        new(2, "Student, 25 on the last day of the month, 26 the next day", Low, [new(2, Day(2001, 2, 1), true)], January, Waiver.Student),
        new(3, "Student, turns 26 on the fee date", Low, [new(3, Day(2001, 1, 31), true)], January, Waiver.None),
        new(4, "Student born on a leap day, fee date 28 February", Low, [new(4, Day(2004, 2, 29), true)], Day(2030, 2, 28), Waiver.Student),
        new(5, "Joint account, one holder is a student of 23", Low,
            [new(5, Day(1985, 7, 4), false), new(6, Day(2003, 3, 15), true)], January, Waiver.Student),
        new(6, "Age 22, not a student", Low, [new(7, Day(2004, 9, 1), false)], January, Waiver.None),
        new(7, "Age 47, balance above the minimum", 200_000, [new(8, Day(1979, 11, 20), false)], January, Waiver.Balance),
        new(8, "Age 17, the youth waiver as today", Low, [new(9, Day(2009, 6, 30), true)], January, Waiver.Youth),
        new(9, "Student of 20, account opened after the release", Low, [new(10, Day(2006, 4, 2), true)], January, Waiver.Student, OpenedAfter: true),
    ];

    public static IReadOnlyList<TestCase> For(Change change) => change.Key switch
    {
        "age" => All.Where(c => !c.OpenedAfter).ToList(),
        "number" => All.Where(c => c.No is 1 or 6 or 7 or 9).ToList(),
        _ => All,
    };
}
