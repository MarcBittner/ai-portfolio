namespace Planner.Api;

public record Estimate(DateOnly Date, Survivor Survivor, bool Eligible, string Rule, int Age,
    int ServiceMonths, decimal High3, decimal AgeReductionPercent, decimal SurvivorReduction,
    decimal Monthly, decimal SupplementMonthly, decimal SurvivorMonthly, IReadOnlyList<string> Steps);

/// <summary>Simplified basic annuity rules published by OPM in the CSRS and FERS Handbook.</summary>
public static class Annuity
{
    public static int MinimumRetirementAgeMonths(int birthYear) => birthYear switch
    {
        < 1948 => 55 * 12,
        <= 1952 => 55 * 12 + 2 * (birthYear - 1947),
        <= 1964 => 56 * 12,
        <= 1969 => 56 * 12 + 2 * (birthYear - 1964),
        _ => 57 * 12,
    };

    public static int AgeMonths(DateOnly birth, DateOnly at)
    {
        var months = (at.Year - birth.Year) * 12 + at.Month - birth.Month;
        return at.Day < birth.Day ? months - 1 : months;
    }

    /// <summary>Creditable days on a 30-day month, up to the retirement date.</summary>
    public static int ServiceDays(Employee e, DateOnly retire)
    {
        var days = 0;
        var counted = DateOnly.MinValue;
        foreach (var p in e.Service.Where(p => Creditable(p)).OrderBy(p => p.Start))
        {
            var start = p.Start > counted ? p.Start : counted.AddDays(1);
            var end = p.End is { } x && x < retire ? x : retire;
            if (end < start) continue;
            var next = end.AddDays(1);
            days += (next.Year - start.Year) * 360 + (next.Month - start.Month) * 30
                    + Math.Min(next.Day, 30) - Math.Min(start.Day, 30);
            counted = end;
        }
        return days;
    }

    public static bool Creditable(ServicePeriod p) => p.Kind switch
    {
        ServiceKind.Civilian => true,
        ServiceKind.Military => p.DepositPaid,
        // Temporary time without retirement deductions counts only before 1989.
        ServiceKind.Temporary => p.Start.Year < 1989 && p.DepositPaid,
        _ => false,
    };

    /// <summary>Highest average pay over any 36 months in a row; pay is assumed unchanged from the latest rate.</summary>
    public static decimal High3(IReadOnlyList<Salary> salaries, DateOnly retire)
    {
        var months = new List<decimal>();
        for (var i = 0; i < salaries.Count; i++)
        {
            var from = salaries[i].Effective;
            var to = i + 1 < salaries.Count ? salaries[i + 1].Effective : retire;
            if (to > retire) to = retire;
            for (var m = from; m < to; m = m.AddMonths(1)) months.Add(salaries[i].Annual);
        }
        if (months.Count == 0) return 0;
        var window = Math.Min(36, months.Count);
        var sum = months.Take(window).Sum();
        var best = sum;
        for (var i = window; i < months.Count; i++)
        {
            sum += months[i] - months[i - window];
            best = Math.Max(best, sum);
        }
        return Math.Round(best / window, 0, MidpointRounding.AwayFromZero);
    }

    public static (bool Eligible, string Rule, decimal ReductionPercent) Eligibility(Employee e, DateOnly retire)
    {
        var age = AgeMonths(e.BirthDate, retire);
        var years = ServiceDays(e, retire) / 360;
        if (e.Plan == Plan.Csrs)
        {
            if (age >= 62 * 12 && years >= 5) return (true, "Age 62 with 5 years", 0);
            if (age >= 60 * 12 && years >= 20) return (true, "Age 60 with 20 years", 0);
            if (age >= 55 * 12 && years >= 30) return (true, "Age 55 with 30 years", 0);
            return (false, "Not yet eligible", 0);
        }
        var mra = MinimumRetirementAgeMonths(e.BirthDate.Year);
        if (age >= 62 * 12 && years >= 5) return (true, "Age 62 with 5 years", 0);
        if (age >= 60 * 12 && years >= 20) return (true, "Age 60 with 20 years", 0);
        if (age >= mra && years >= 30) return (true, "Minimum age with 30 years", 0);
        if (age >= mra && years >= 10)
            return (true, "Minimum age with 10 years (reduced)", Math.Round((62 * 12 - age) * 5m / 12, 2));
        return (false, "Not yet eligible", 0);
    }

    public static Estimate Calculate(Employee e, DateOnly retire, Survivor survivor)
    {
        var (eligible, rule, reduction) = Eligibility(e, retire);
        var age = AgeMonths(e.BirthDate, retire) / 12;
        var actualDays = ServiceDays(e, retire);
        var sickDays = (int)(e.SickLeaveHours * 360m / 2087);
        var months = (actualDays + sickDays) / 30;
        var high3 = High3(e.Salaries, retire);
        if (!eligible)
            return new Estimate(retire, survivor, false, rule, age, months, high3, 0, 0, 0, 0, 0,
                ["The age and service rules for an immediate retirement are not met on this date."]);

        var years = months / 12m;
        var steps = new List<string>
        {
            $"Service counted: {months / 12} years {months % 12} months, including {e.SickLeaveHours} hours of unused sick leave.",
            $"High-3 average salary: ${high3:N0}.",
        };

        decimal annual;
        if (e.Plan == Plan.Fers)
        {
            var rate = age >= 62 && actualDays >= 20 * 360 ? 1.1m : 1.0m;
            annual = high3 * rate / 100 * years;
            steps.Add($"FERS: {rate}% x high-3 x {years:0.##} years = ${annual:N0} a year.");
        }
        else
        {
            var percent = 1.5m * Math.Min(5, years) + 1.75m * Math.Clamp(years - 5, 0, 5) + 2m * Math.Max(0, years - 10);
            // The 80% limit does not apply to the part bought by sick leave.
            var sickPercent = 2m * (sickDays / 360m);
            percent = Math.Min(percent, 80m + sickPercent);
            annual = high3 * percent / 100;
            steps.Add($"CSRS: 1.5% for 5 years, 1.75% for 5, then 2% = {percent:0.##}% of high-3 = ${annual:N0} a year.");
        }

        if (reduction > 0)
        {
            annual -= annual * reduction / 100;
            steps.Add($"Age reduction: {reduction}% (5% for each year under 62).");
        }

        decimal cost = 0, survivorAnnual = 0;
        if (survivor != Survivor.None)
        {
            var share = survivor == Survivor.Full ? 1m : 0.5m;
            if (e.Plan == Plan.Fers)
            {
                cost = annual * (survivor == Survivor.Full ? 0.10m : 0.05m);
                survivorAnnual = annual * 0.5m * share;
            }
            else
            {
                var basis = annual * share;
                cost = Math.Min(basis, 3600) * 0.025m + Math.Max(0, basis - 3600) * 0.10m;
                survivorAnnual = basis * 0.55m;
            }
            steps.Add($"{survivor} survivor benefit: ${cost:N0} a year less for you; ${survivorAnnual:N0} a year to your survivor.");
        }

        var supplement = 0m;
        if (e.Plan == Plan.Fers && reduction == 0 && age < 62)
        {
            var fersYears = Math.Min(40, actualDays / 360);
            supplement = Math.Round(e.SocialSecurityAt62 * fersYears / 40);
            steps.Add($"Supplement until age 62: ${e.SocialSecurityAt62:N0} x {fersYears}/40 = ${supplement:N0} a month.");
        }

        return new Estimate(retire, survivor, true, rule, age, months, high3, reduction,
            Math.Round(cost / 12), Math.Floor((annual - cost) / 12), supplement, Math.Floor(survivorAnnual / 12), steps);
    }

    /// <summary>First eligible date, and first date with no age reduction, from today on.</summary>
    public static (DateOnly Earliest, DateOnly Unreduced, DateOnly At62) Milestones(Employee e, DateOnly today)
    {
        var at62 = e.BirthDate.AddYears(62) is var d && d > today ? d : today;
        DateOnly? earliest = null, unreduced = null;
        for (var day = today; day <= today.AddYears(30) && unreduced is null; day = day.AddDays(1))
        {
            var (ok, _, cut) = Eligibility(e, day);
            if (!ok) continue;
            earliest ??= day;
            if (cut == 0) unreduced = day;
        }
        return (earliest ?? at62, unreduced ?? at62, at62);
    }
}
