namespace FacilityDesk;

public enum Sector { Healthcare, Industrial, Retail }

public sealed record Site(string Id, string Name, Sector Sector);

public sealed record Asset(string Id, string SiteId, string Kind, string Name, double Limit, string Unit, double[] Weekly);

public sealed record Cycle(string Id, string SiteId, string Sterilizer, double TempC, double HoldMin, double PressureKpa, bool IndicatorOk);

public sealed record Request(string Id, string SiteId, string Summary, string Hazard, int Severity);

public sealed record WeekMetric(int Week, double LeadTimeHours, int Reopened, int Deploys, int AiAssistedChanges, int AiChangesReviewed);

public sealed record Prediction(string AssetId, double SlopePerWeek, double Latest, double? WeeksToLimit, string Band);

public sealed record Verdict(string CycleId, bool Release, List<string> Reasons);

public sealed record DispatchItem(int Rank, string Ref, string SiteId, string Action, int Score, string Why);

public static class Predictive
{
    public static double Slope(double[] y)
    {
        var n = y.Length;
        if (n < 2) return 0;
        double mx = (n - 1) / 2.0, my = y.Average(), num = 0, den = 0;
        for (var i = 0; i < n; i++) { num += (i - mx) * (y[i] - my); den += (i - mx) * (i - mx); }
        return num / den;
    }

    public static Prediction Predict(Asset a)
    {
        var s = Slope(a.Weekly);
        var last = a.Weekly[^1];
        double? weeks = last >= a.Limit ? 0 : s > 1e-9 ? (a.Limit - last) / s : null;
        var band = weeks is null ? "stable" : weeks <= 2 ? "act-now" : weeks <= 6 ? "plan" : "watch";
        return new Prediction(a.Id, Math.Round(s, 3), last, weeks is null ? null : Math.Round(weeks.Value, 1), band);
    }
}

public static class Sterilizer
{
    public const double MinTempC = 132, MinHoldMin = 4, MinPressureKpa = 200;

    public static Verdict Check(Cycle c)
    {
        var r = new List<string>();
        if (c.TempC < MinTempC) r.Add($"temperature {c.TempC} C is below {MinTempC} C");
        if (c.HoldMin < MinHoldMin) r.Add($"hold {c.HoldMin} min is below {MinHoldMin} min");
        if (c.PressureKpa < MinPressureKpa) r.Add($"pressure {c.PressureKpa} kPa is below {MinPressureKpa} kPa");
        if (!c.IndicatorOk) r.Add("chemical indicator did not change");
        return new Verdict(c.Id, r.Count == 0, r);
    }
}

public static class Dispatcher
{
    static int SectorWeight(Sector s) => s switch { Sector.Healthcare => 30, Sector.Industrial => 20, _ => 10 };

    public static List<DispatchItem> Plan(string? siteId)
    {
        var sectors = Seed.Sites.ToDictionary(s => s.Id, s => s.Sector);
        var raw = new List<(string Ref, string Site, string Action, int Score, string Why)>();
        foreach (var q in Seed.Requests.Where(q => siteId is null || q.SiteId == siteId))
            raw.Add((q.Id, q.SiteId, q.Summary, 100 + q.Severity * 10 + SectorWeight(sectors[q.SiteId]),
                $"safety hazard: {q.Hazard}, severity {q.Severity}"));
        foreach (var c in Seed.Cycles.Where(c => siteId is null || c.SiteId == siteId))
        {
            var v = Sterilizer.Check(c);
            if (!v.Release)
                raw.Add((c.Id, c.SiteId, $"Quarantine load from {c.Sterilizer} and re-run the cycle", 90 + SectorWeight(sectors[c.SiteId]),
                    "sterilization out of spec: " + string.Join("; ", v.Reasons)));
        }
        foreach (var a in Seed.Assets.Where(a => siteId is null || a.SiteId == siteId))
        {
            var p = Predictive.Predict(a);
            if (p.Band is "act-now" or "plan")
                raw.Add((a.Id, a.SiteId, $"Service {a.Name} before it reaches {a.Limit} {a.Unit}",
                    (p.Band == "act-now" ? 70 : 40) + SectorWeight(sectors[a.SiteId]),
                    $"predictive maintenance: {p.WeeksToLimit} weeks to limit at {p.SlopePerWeek} {a.Unit}/week"));
        }
        return raw.OrderByDescending(x => x.Score).ThenBy(x => x.Ref, StringComparer.Ordinal)
            .Select((x, i) => new DispatchItem(i + 1, x.Ref, x.Site, x.Action, x.Score, x.Why)).ToList();
    }
}

public sealed record Finding(string Metric, string Observation, string Countermeasure);

public static class Improvement
{
    public static double AiReviewRate(WeekMetric w) => w.AiAssistedChanges == 0 ? 1 : (double)w.AiChangesReviewed / w.AiAssistedChanges;

    public static List<Finding> Review(IReadOnlyList<WeekMetric> weeks)
    {
        var f = new List<Finding>();
        var lead = Predictive.Slope(weeks.Select(w => w.LeadTimeHours).ToArray());
        if (lead > 0)
            f.Add(new("lead time", $"rose {lead:F1} h per week to {weeks[^1].LeadTimeHours} h",
                "Cap work in progress per engineer at 3 and swarm on the oldest ticket first."));
        var reopen = Predictive.Slope(weeks.Select(w => (double)w.Reopened).ToArray());
        if (reopen > 0)
            f.Add(new("reopened tickets", $"rose {reopen:F1} per week to {weeks[^1].Reopened}",
                "Add the failing case as a test before closing; review the three most reopened components."));
        var last = weeks[^1];
        if (AiReviewRate(last) < 1)
            f.Add(new("AI-assisted changes", $"{last.AiChangesReviewed} of {last.AiAssistedChanges} reviewed by a second engineer",
                "Block merge of AI-assisted changes until a named reviewer signs off."));
        if (f.Count == 0) f.Add(new("all", "no metric is trending the wrong way", "Hold the standard work and set a tighter target."));
        return f;
    }
}

public static class Seed
{
    public static readonly Site[] Sites =
    {
        new("S-HOSP", "Northside Hospital sterile processing", Sector.Healthcare),
        new("S-PLANT", "Harbor packaging plant", Sector.Industrial),
        new("S-STORE", "Downtown grocery store 114", Sector.Retail),
    };

    public static readonly Asset[] Assets =
    {
        new("A-AUTO1", "S-HOSP", "autoclave", "Autoclave 1 door gasket", 8.0, "mm wear", new[] { 3.1, 3.6, 4.2, 4.9, 5.7, 6.4 }),
        new("A-CMP7", "S-PLANT", "compressor", "Compressor 7 bearing", 7.1, "mm/s vibration", new[] { 2.4, 2.5, 2.4, 2.6, 2.5, 2.6 }),
        new("A-CONV3", "S-PLANT", "conveyor", "Conveyor 3 motor", 89.0, "C winding", new[] { 62.0, 65.0, 69.0, 72.0, 77.0, 82.0 }),
        new("A-WALK2", "S-STORE", "freezer", "Walk-in freezer 2 compressor", 6.0, "A draw", new[] { 3.0, 3.1, 3.1, 3.2, 3.4, 3.4 }),
    };

    public static readonly Cycle[] Cycles =
    {
        new("CY-2201", "S-HOSP", "Autoclave 1", 134.0, 4.5, 215, true),
        new("CY-2202", "S-HOSP", "Autoclave 1", 131.2, 4.5, 214, true),
        new("CY-2203", "S-HOSP", "Autoclave 2", 134.1, 3.0, 213, false),
    };

    public static readonly Request[] Requests =
    {
        new("SR-501", "S-PLANT", "Replace guard on Conveyor 3 pinch point", "unguarded pinch point", 5),
        new("SR-502", "S-STORE", "Mop and cone wet floor at entrance", "slip hazard", 2),
        new("SR-503", "S-HOSP", "Repair eyewash station in decontamination room", "chemical splash response", 4),
        new("SR-504", "S-STORE", "Replace burnt-out exit sign", "egress lighting", 3),
    };

    public static readonly WeekMetric[] Weeks =
    {
        new(1, 41, 6, 9, 5, 5),
        new(2, 44, 7, 8, 6, 6),
        new(3, 47, 9, 10, 8, 7),
        new(4, 52, 11, 9, 9, 7),
        new(5, 55, 12, 8, 11, 8),
        new(6, 61, 15, 7, 12, 8),
    };
}
