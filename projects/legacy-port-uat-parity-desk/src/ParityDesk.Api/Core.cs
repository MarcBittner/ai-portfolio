namespace ParityDesk.Api;

public record Claim(string Id, string Title, decimal Monthly, int WeeksLate, bool Waiver, decimal Prior);
public record Outcome(decimal Reduction, decimal Net, decimal Recoup, decimal Pay);
public record Params(decimal RatePerWeek, int MaxWeeks, decimal RecoupCap);
public record Requirement(string Id, string Statement, string LegacySource, string Acceptance, string Category, string Fix);

public record CodePath(string Rule, string Legacy, string Ported, string Parameter, string Sql);

public static class Legacy
{
    public static Outcome Calc(Claim c, Params p)
    {
        var weeks = Math.Min(c.WeeksLate, p.MaxWeeks);
        var reduction = c.Waiver ? 0m : Math.Round(c.Monthly * p.RatePerWeek * weeks, 2, MidpointRounding.AwayFromZero);
        var net = c.Monthly - reduction;
        var recoup = Math.Min(c.Prior, Math.Round(net * p.RecoupCap, 2, MidpointRounding.AwayFromZero));
        return new Outcome(reduction, net, recoup, net - recoup);
    }
}

public static class Ported
{
    public static Outcome Calc(Claim c, Params p, ISet<string> fixes)
    {
        var weeks = Math.Min(c.WeeksLate, p.MaxWeeks);
        var raw = c.Monthly * p.RatePerWeek * weeks;
        var waived = c.Waiver && (fixes.Contains("R2") || c.WeeksLate < p.MaxWeeks);
        var rounding = fixes.Contains("R1") ? MidpointRounding.AwayFromZero : MidpointRounding.ToEven;
        var reduction = waived ? 0m : Math.Round(raw, 2, rounding);
        var net = c.Monthly - reduction;
        var basis = fixes.Contains("R3") ? net : c.Monthly;
        var recoup = Math.Min(c.Prior, Math.Round(basis * p.RecoupCap, 2, MidpointRounding.AwayFromZero));
        return new Outcome(reduction, net, recoup, net - recoup);
    }
}

public record ParityRow(Claim Claim, Outcome Legacy, Outcome Ported, bool Match, decimal Delta, string[] Suspects);
public record Defect(string Id, string Rule, string Title, string Category, string Severity, string[] Cases, decimal Exposure, string Repro, string Fix, string Status);

public static class Spec
{
    public static readonly Params Default = new(0.02m, 10, 0.25m);

    public static readonly Requirement[] Requirements =
    {
        new("R1", "A late filing reduces the monthly benefit by 2% per week late, and the reduction is rounded to the cent with half-cents rounded up.",
            "BenefitCalc.btnCalc_Click (Winforms), Math.Round(x, 2, AwayFromZero)",
            "Benefit 1,000.25 filed 1 week late: reduction 20.01.", "Rounding", "Round the reduction away from zero, as the legacy form does."),
        new("R2", "A claimant with an approved waiver owes no late reduction, however late the filing is. The legacy rule has no week limit on a waiver.",
            "BenefitCalc.ApplyWaiver, checked before the week count",
            "Waiver, 12 weeks late: reduction 0.00.", "Boundary", "Apply the waiver before the week cap, not only under the cap."),
        new("R3", "A prior overpayment is recovered from the benefit after the late reduction, up to 25% of what is left, and never more than is owed.",
            "BenefitCalc.Recoup, basis is the net benefit",
            "Benefit 2,000.00, 5 weeks late, 900.00 owed: recovery 450.00.", "Basis", "Take the 25% cap on the net benefit, not the gross."),
    };

    public static readonly CodePath[] CodeMap =
    {
        new("R1", "BenefitCalc.btnCalc_Click", "Ported.Calc, reduction rounding", "rule_params.rate_per_week", "fn_ClaimOutcome: Reduction (ROUND)"),
        new("R2", "BenefitCalc.ApplyWaiver", "Ported.Calc, waiver check", "rule_params.max_weeks", "fn_ClaimOutcome: Reduction (waiver first)"),
        new("R3", "BenefitCalc.Recoup", "Ported.Calc, recovery basis", "rule_params.recoup_cap", "fn_ClaimOutcome: Recovery (on Net)"),
    };

    public static readonly Claim[] Claims =
    {
        new("C-101", "On time, nothing owed", 1800.00m, 0, false, 0m),
        new("C-102", "One week late, half-cent edge", 1000.25m, 1, false, 0m),
        new("C-103", "One week late, other half-cent edge", 1500.25m, 1, false, 0m),
        new("C-104", "Three weeks late, plain rounding", 1234.00m, 3, false, 0m),
        new("C-105", "Waiver, three weeks late", 1600.00m, 3, true, 0m),
        new("C-106", "Waiver, twelve weeks late", 1600.00m, 12, true, 0m),
        new("C-107", "Late and repaying an old overpayment", 2000.00m, 5, false, 900m),
        new("C-108", "Small overpayment, below the cap", 2000.00m, 5, false, 100m),
        new("C-109", "Capped at ten weeks, repaying", 1400.00m, 14, false, 2000m),
        new("C-110", "On time, repaying", 2400.00m, 0, false, 800m),
    };

    public static readonly Dictionary<string, (string Title, string Repro)> DefectText = new()
    {
        ["R1"] = ("Reduction is off by one cent on some claims", "Open C-102: legacy 20.01, port 20.00."),
        ["R2"] = ("Waiver is ignored on long-overdue claims", "Open C-106: legacy reduction 0.00, port 320.00."),
        ["R3"] = ("Overpayment recovery takes too much", "Open C-107: legacy recovers 450.00, port 500.00."),
    };

    public static ParityRow[] Parity(Params p, ISet<string> fixes) => Claims.Select(c => Row(c, p, fixes)).ToArray();

    static ParityRow Row(Claim c, Params p, ISet<string> fixes)
    {
        var l = Legacy.Calc(c, p);
        var n = Ported.Calc(c, p, fixes);
        var match = l == n;
        var suspects = match
            ? Array.Empty<string>()
            : Requirements.Select(r => r.Id).Where(id => !fixes.Contains(id) && Ported.Calc(c, p, new HashSet<string>(fixes) { id }) != n).ToArray();
        return new ParityRow(c, l, n, match, n.Pay - l.Pay, suspects);
    }

    public static Defect[] Defects(Params p, ISet<string> fixes)
    {
        var rows = Parity(p, new HashSet<string>());
        var open = Parity(p, fixes);
        var list = new List<Defect>();
        foreach (var r in Requirements)
        {
            var hit = rows.Where(x => !x.Match && x.Suspects.Contains(r.Id)).ToArray();
            if (hit.Length == 0) continue;
            var exposure = hit.Sum(x => Math.Abs(x.Delta));
            var (title, repro) = DefectText[r.Id];
            var status = fixes.Contains(r.Id) ? "resolved" : "open";
            list.Add(new Defect("UAT-" + r.Id[1..], r.Id, title, r.Category, Severity(exposure, hit.Length), hit.Select(x => x.Claim.Id).ToArray(), exposure, repro, r.Fix, status));
        }
        return list.ToArray();
    }

    public static string Severity(decimal exposure, int cases) => exposure >= 100m ? "high" : exposure >= 1m || cases > 1 ? "medium" : "low";
}
