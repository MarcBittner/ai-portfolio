namespace MakeupDesk.Domain;

/// <summary>Invented unit. The day is fixed, so the sample keeps the same pressure at year end whenever it is opened.</summary>
public static class Sample
{
    public static readonly DateOnly Today = new(2027, 8, 9);
    public static readonly UnitRules Rules = new(90, 4);

    static DateOnly D(int month, int day) => new(2027, month, day);

    public static State State()
    {
        Member[] members =
        [
            new(1, "Capt. Lena Orsini", Role.Approver, "0000100001"),
            new(2, "MSgt. Ruth Amado", Role.Approver, "0000100002"),
            new(3, "SrA. Kit Paller", Role.Clerk, "0000100003"),
            new(4, "TSgt. Mara Quill", Role.Member, "0000100004"),
            new(5, "SrA. Dale Whitlock", Role.Member, "0000100005"),
            new(6, "A1C. Teo Brandt", Role.Member, "0000100006"),
            new(7, "SSgt. Ines Calloway", Role.Member, "0000100007"),
            new(8, "SrA. Noor Haddad", Role.Member, "0000100008"),
            new(9, "Amn. Felix Ostrow", Role.Member, "0000100009"),
            new(10, "SrA. Petra Voss", Role.Member, "0000100010"),
            new(11, "TSgt. Omar Lindqvist", Role.Member, "0000100011"),
            new(12, "SSgt. Colin Park", Role.Member, "0000100012"),
        ];

        var duties = new List<Duty>();
        foreach (var m in members)
            foreach (var day in new[] { D(8, 14), D(8, 15), D(9, 11), D(9, 12) })
                duties.Add(new(m.Id, day, Duty.Drill, 2));
        for (var d = D(8, 23); d <= D(8, 29); d = d.AddDays(1)) duties.Add(new(5, d, Duty.Orders, 0));
        for (var d = D(8, 16); d <= D(8, 30); d = d.AddDays(1)) duties.Add(new(10, d, Duty.Orders, 0));

        MakeupDay[] days =
        [
            new(D(8, 21), "TSgt. Hale", 2), new(D(8, 27), "SMSgt. Roe", 1), new(D(8, 28), "SMSgt. Roe", 2),
            new(D(9, 18), "TSgt. Hale", 2), new(D(9, 25), "MSgt. Iyer", 1), new(D(10, 2), "MSgt. Iyer", 3),
        ];

        Request[] requests =
        [
            Ask(1, 4, D(7, 10), 2, D(8, 21), 7, 15, "Child care fell through"),
            Ask(2, 5, D(6, 5), 2, D(8, 28), 7, 15, "Surgery follow-up"),
            Ask(3, 6, D(7, 10), 1, D(8, 21), 8, 12, "Exam at college"),
            Ask(4, 7, D(7, 11), 2, D(10, 2), 7, 15, "Funeral in the family"),
            Ask(5, 8, D(7, 10), 2, D(8, 14), 7, 15, "Shift at civilian job"),
            Ask(6, 9, D(7, 11), 2, D(9, 18), 8, 14, "Car broke down"),
            Ask(7, 10, D(6, 6), 2, D(8, 28), 7, 15, "Medical appointment"),
            Ask(8, 11, D(7, 10), 2, D(9, 18), 7, 15, "No contact with the unit") with { Excused = false },
            Ask(9, 2, D(7, 11), 1, D(9, 18), 8, 12, "Civilian travel"),
            Ask(10, 12, D(6, 5), 2, D(8, 21), 7, 15, "Illness") with { Status = Status.Approved, Version = 2, DecidedBy = "MSgt. Ruth Amado" },
        ];
        return new(Today, Rules, members, duties, days, requests);
    }

    static Request Ask(int id, int member, DateOnly missed, int periods, DateOnly day, int from, int to, string reason) =>
        new(id, member, missed, periods, true, reason, day, new(from, 0), new(to, 0), Status.Open, 1, null, null);
}
