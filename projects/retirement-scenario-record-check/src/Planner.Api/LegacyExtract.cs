using System.Globalization;

namespace Planner.Api;

/// <summary>Reads the fixed-width extract of the old personnel system.</summary>
public static class LegacyExtract
{
    // 01 id(6) birth(8) plan(1) sickHours(4) ss62(5) title(30)
    // 02 start(8) end(8, blank = current) kind(1) deposit(1) office(30)
    // 03 effective(8) annual(7)
    public static Employee Parse(string extract)
    {
        string? id = null, title = null;
        var plan = Plan.Fers;
        var birth = default(DateOnly);
        var sick = 0;
        var socialSecurity = 0m;
        var service = new List<ServicePeriod>();
        var salaries = new List<Salary>();
        var number = 0;

        foreach (var raw in extract.Split('\n'))
        {
            number++;
            var line = raw.TrimEnd('\r');
            if (line.Length == 0) continue;
            try
            {
                switch (line[..2])
                {
                    case "01":
                        id = line.Substring(2, 6);
                        birth = Date(line.Substring(8, 8));
                        plan = line[16] switch { 'F' => Plan.Fers, 'C' => Plan.Csrs, var c => throw new FormatException($"plan code '{c}'") };
                        sick = Number(line.Substring(17, 4));
                        socialSecurity = Number(line.Substring(21, 5));
                        title = line[26..].Trim();
                        break;
                    case "02":
                        var end = line.Substring(10, 8).Trim();
                        var kind = line[18] switch
                        {
                            'C' => ServiceKind.Civilian, 'T' => ServiceKind.Temporary, 'M' => ServiceKind.Military,
                            var c => throw new FormatException($"service code '{c}'")
                        };
                        var period = new ServicePeriod(Date(line.Substring(2, 8)), end.Length == 0 ? null : Date(end), kind, line[19] == 'Y', line[20..].Trim());
                        if (period.End < period.Start) throw new FormatException("service ends before it starts");
                        service.Add(period);
                        break;
                    case "03":
                        salaries.Add(new Salary(Date(line.Substring(2, 8)), Number(line.Substring(10, 7))));
                        break;
                    default:
                        throw new FormatException($"record type '{line[..2]}'");
                }
            }
            catch (Exception e) when (e is FormatException or ArgumentOutOfRangeException or IndexOutOfRangeException)
            {
                throw new FormatException($"Legacy extract line {number}: {e.Message}", e);
            }
        }

        if (id is null) throw new FormatException("Legacy extract has no 01 record");
        return new Employee(id, title!, plan, birth, sick, socialSecurity,
            service.OrderBy(p => p.Start).ToList(), salaries.OrderBy(s => s.Effective).ToList());
    }

    private static DateOnly Date(string s) => DateOnly.ParseExact(s, "yyyyMMdd", CultureInfo.InvariantCulture);
    private static int Number(string s) => int.Parse(s, NumberStyles.None, CultureInfo.InvariantCulture);
}
