namespace Planner.Api;

/// <summary>Invented employees, in the legacy extract layout and as the payroll service reports them.</summary>
public static class Seed
{
    public record Person(string Id, string Extract, IReadOnlyList<Salary> Payroll);

    private static Salary Pay(int year, int annual) => new(new DateOnly(year, 1, 1), annual);

    private static string Header(string id, string birth, char plan, int sick, int socialSecurity, string title) =>
        $"01{id}{birth}{plan}{sick:0000}{socialSecurity:00000}{title}";

    private static string Period(string start, string end, char kind, char deposit, string office) =>
        $"02{start}{end,-8}{kind}{deposit}{office}";

    private static string Rate(int year, int annual) => $"03{year}0101{annual:0000000}";

    public static readonly IReadOnlyList<Person> People =
    [
        new("100417", string.Join('\n',
            Header("100417", "19700615", 'F', 1040, 2180, "Claims examiner"),
            Period("19900903", "19940902", 'M', 'N', "Army"),
            Period("19980803", "", 'C', 'N', "Benefits claims office"),
            Rate(1998, 41000), Rate(2008, 68000), Rate(2018, 89000), Rate(2023, 101500), Rate(2025, 108200)),
            [Pay(1998, 41000), Pay(2008, 68000), Pay(2018, 89000), Pay(2023, 101500), Pay(2025, 112400)]),
        new("100902", string.Join('\n',
            Header("100902", "19640220", 'C', 1800, 0, "Records supervisor"),
            Period("19830711", "19890324", 'C', 'N', "Records center"),
            Period("19930503", "", 'C', 'N', "Personnel records branch"),
            Rate(1983, 19000), Rate(1993, 36000), Rate(2012, 82000), Rate(2024, 118000)),
            [Pay(1983, 19000), Pay(1993, 36000), Pay(2012, 82000), Pay(2024, 118000)]),
        new("101266", string.Join('\n',
            Header("101266", "19751108", 'F', 312, 1960, "IT specialist"),
            Period("20010604", "20020531", 'T', 'N', "Summer and term hire"),
            Period("20070917", "", 'C', 'N', "Information systems division"),
            Rate(2007, 62000), Rate(2016, 94000), Rate(2024, 121000)),
            [Pay(2007, 62000), Pay(2016, 94000), Pay(2024, 121000)]),
    ];
}
