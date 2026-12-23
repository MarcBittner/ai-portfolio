namespace Planner.Api;

public record Finding(string Id, string Kind, bool Blocking, string Title, string Detail, string? Document,
    bool Resolved, decimal MonthlyEffect);

public record Checked(Employee Record, IReadOnlyList<Finding> Findings);

/// <summary>Compares the legacy record with the payroll service and the service rules.</summary>
public static class RecordCheck
{
    private record Issue(string Id, string Kind, bool Blocking, string Title, string Detail, string? Document,
        Func<Employee, Employee>? Fix);

    public static Checked Run(Employee legacy, IReadOnlyList<Salary> payroll, IReadOnlySet<string> resolved, DateOnly today)
    {
        var issues = Find(legacy, payroll).ToList();
        var record = issues.Where(i => resolved.Contains(i.Id) && i.Fix is not null).Aggregate(legacy, (e, i) => i.Fix!(e));

        // Dollar effects are measured at one fixed date so that they can be compared with each other.
        var date = Annuity.Milestones(record, today).At62;
        var findings = issues.Select(i =>
        {
            var effect = 0m;
            if (i.Fix is not null)
            {
                var isResolved = resolved.Contains(i.Id);
                var without = isResolved
                    ? issues.Where(o => o.Id != i.Id && resolved.Contains(o.Id) && o.Fix is not null).Aggregate(legacy, (e, o) => o.Fix!(e))
                    : record;
                var with = isResolved ? record : i.Fix(record);
                effect = Annuity.Calculate(with, date, Survivor.None).Monthly - Annuity.Calculate(without, date, Survivor.None).Monthly;
            }
            return new Finding(i.Id, i.Kind, i.Blocking, i.Title, i.Detail, i.Document, resolved.Contains(i.Id), effect);
        }).ToList();
        return new Checked(record, findings);
    }

    private static IEnumerable<Issue> Find(Employee e, IReadOnlyList<Salary> payroll)
    {
        var periods = e.Service;
        var coveredTo = DateOnly.MinValue;
        for (var i = 0; i < periods.Count; i++)
        {
            var p = periods[i];
            if (i > 0 && p.Kind == ServiceKind.Civilian && periods[i - 1].Kind == ServiceKind.Civilian
                && p.Start.DayNumber - coveredTo.DayNumber > 31)
            {
                var from = coveredTo.AddDays(1);
                var to = p.Start.AddDays(-1);
                yield return new Issue($"gap-{from:yyyyMMdd}", "Gap in service", true,
                    $"Break in your record from {from:MMM yyyy} to {to:MMM yyyy}",
                    "If you were employed then, the personnel action form for that appointment adds the time. If you were not, confirm with your HR office.",
                    "SF-50 personnel action",
                    emp => emp with { Service = [.. emp.Service, new ServicePeriod(from, to, ServiceKind.Civilian, false, "Added from SF-50")] });
            }
            if (p.End is { } end && end > coveredTo) coveredTo = end;

            if (p.Kind == ServiceKind.Military && !p.DepositPaid)
                yield return new Issue($"deposit-{p.Start:yyyyMMdd}", "Military deposit", true,
                    $"Military time from {p.Start:MMM yyyy} to {p.End:MMM yyyy} needs a deposit",
                    "The old system shows no deposit payment. The time counts toward eligibility and pay only when the deposit is paid before you retire.",
                    "Deposit paid receipt and DD-214",
                    emp => emp with { Service = emp.Service.Select(x => x.Start == p.Start && x.Kind == ServiceKind.Military ? x with { DepositPaid = true } : x).ToList() });

            if (p.Kind == ServiceKind.Temporary && !Annuity.Creditable(p))
                yield return new Issue($"temp-{p.Start:yyyyMMdd}", "Temporary time", false,
                    $"Temporary appointment from {p.Start:MMM yyyy} to {p.End:MMM yyyy} does not count",
                    "Temporary time after 1988 without retirement deductions cannot be credited. Your estimate already leaves it out.",
                    null, null);
        }

        foreach (var paid in payroll)
        {
            var onFile = e.Salaries.FirstOrDefault(s => s.Effective == paid.Effective);
            if (onFile is null || onFile.Annual == paid.Annual) continue;
            yield return new Issue($"salary-{paid.Effective:yyyyMMdd}", "Salary mismatch", true,
                $"Salary from {paid.Effective:MMM yyyy} differs between systems",
                $"Personnel record: ${onFile.Annual:N0}. Payroll service: ${paid.Annual:N0}. The estimate uses the personnel record until this is corrected.",
                "Earnings and leave statement",
                emp => emp with { Salaries = emp.Salaries.Select(s => s.Effective == paid.Effective ? paid : s).ToList() });
        }
    }
}
