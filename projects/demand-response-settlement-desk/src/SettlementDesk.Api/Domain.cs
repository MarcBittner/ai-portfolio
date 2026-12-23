using System.Globalization;

namespace SettlementDesk;

public record ProgramRule(string Code, string Name, int MinKw, int MaxNoticeMin, int MaxMeterIntervalMin,
    int BaselineDays, int BaselineUse, decimal EnergyPrice, decimal CapacityPrice, decimal PenaltyRate);

public record Site(int Id, int CustomerId, string Customer, decimal SharePct, string Name, string Resource, string Zone,
    string MeterId, string? UtilityAccount, int NameplateKw, int TestedKw, int NoticeMin, int MeterIntervalMin, bool EmergencyPermit);

public record Check(string Rule, bool Passed, string Detail);

public static class Eligibility
{
    public static IReadOnlyList<Check> Evaluate(Site s, ProgramRule p, int committedKw, int committedElsewhereKw)
    {
        var free = s.TestedKw - committedElsewhereKw;
        var checks = new List<Check>
        {
            new("Minimum size", committedKw >= p.MinKw, $"offering {committedKw} kW, program minimum {p.MinKw} kW"),
            new("Tested capacity", committedKw <= free,
                $"tested {s.TestedKw} kW, {committedElsewhereKw} kW already committed elsewhere, {Math.Max(free, 0)} kW free"),
            new("Response notice", s.NoticeMin <= p.MaxNoticeMin, $"site needs {s.NoticeMin} min, program allows {p.MaxNoticeMin} min"),
            new("Meter interval", s.MeterIntervalMin <= p.MaxMeterIntervalMin,
                $"meter records every {s.MeterIntervalMin} min, program needs {p.MaxMeterIntervalMin} min or finer"),
            new("Utility account", !string.IsNullOrWhiteSpace(s.UtilityAccount), s.UtilityAccount ?? "no utility account on file"),
        };
        if (s.Resource == "generator")
            checks.Add(new("Emergency run permit", s.EmergencyPermit, s.EmergencyPermit ? "permit on file" : "no air permit on file for emergency running"));
        return checks;
    }
}

public record Reading(DateTime StartsAt, decimal Kw);
public record EventWindow(DateOnly Day, int StartHour, int EndHour);
public record BaselineDay(DateOnly Day, decimal AverageKw, bool Used);
public record HourLine(int Hour, decimal BaselineKw, decimal ActualKw, decimal ReductionKw);

public record Settlement(
    string Status, IReadOnlyList<string> Missing, IReadOnlyList<BaselineDay> BaselineDays, IReadOnlyList<HourLine> Hours,
    int CommittedKw, decimal DeliveredKw, decimal PerformancePct, decimal Mwh,
    decimal EnergyAmount, decimal CapacityAmount, decimal Penalty, decimal Net, decimal CustomerAmount, decimal RetainedAmount);

public static class Calculator
{
    static decimal Money(decimal v) => Math.Round(v, 2, MidpointRounding.AwayFromZero);

    /// <summary>"High X of Y" baseline: of the last Y weekdays without an event, average the X with the highest load.</summary>
    public static Settlement Settle(ProgramRule p, EventWindow ev, int committedKw, decimal sharePct,
        IReadOnlyCollection<Reading> readings, IReadOnlySet<DateOnly> eventDays, bool keepEventDays = false)
    {
        var load = readings.ToDictionary(r => r.StartsAt, r => r.Kw);
        var hours = Enumerable.Range(ev.StartHour, ev.EndHour - ev.StartHour).ToArray();
        var days = new List<DateOnly>();
        for (var d = ev.Day.AddDays(-1); days.Count < p.BaselineDays && d > ev.Day.AddDays(-60); d = d.AddDays(-1))
        {
            if (d.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday) continue;
            if (!keepEventDays && eventDays.Contains(d)) continue;
            days.Add(d);
        }

        var missing = days.Append(ev.Day)
            .SelectMany(d => hours.Select(h => d.ToDateTime(new TimeOnly(h, 0))))
            .Where(t => !load.ContainsKey(t))
            .Select(t => t.ToString("yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture))
            .ToList();
        if (missing.Count > 0)
            return new("held", missing, [], [], committedKw, 0, 0, 0, 0, 0, 0, 0, 0, 0);

        decimal At(DateOnly d, int h) => load[d.ToDateTime(new TimeOnly(h, 0))];
        var ranked = days.Select(d => (Day: d, Avg: hours.Average(h => At(d, h)))).OrderByDescending(x => x.Avg).ToList();
        var used = ranked.Take(p.BaselineUse).Select(x => x.Day).ToList();
        var baselineDays = ranked.OrderByDescending(x => x.Day)
            .Select(x => new BaselineDay(x.Day, Math.Round(x.Avg, 1), used.Contains(x.Day))).ToList();

        var lines = hours.Select(h =>
        {
            var baseline = Math.Round(used.Average(d => At(d, h)), 1, MidpointRounding.AwayFromZero);
            var actual = At(ev.Day, h);
            return new HourLine(h, baseline, actual, baseline - actual);
        }).ToList();

        var delivered = Math.Round(lines.Average(l => l.ReductionKw), 1, MidpointRounding.AwayFromZero);
        var mwh = Math.Round(lines.Sum(l => Math.Max(l.ReductionKw, 0)) / 1000m, 3, MidpointRounding.AwayFromZero);
        var shortMwh = lines.Sum(l => Math.Max(committedKw - l.ReductionKw, 0)) / 1000m;
        var energy = Money(mwh * p.EnergyPrice);
        var capacity = Money(committedKw / 1000m * p.CapacityPrice);
        var penalty = Money(shortMwh * p.PenaltyRate);
        var net = energy + capacity - penalty;
        var customer = Money(net * sharePct / 100m);
        return new("calculated", [], baselineDays, lines, committedKw, delivered,
            Math.Round(delivered / committedKw * 100m, 1), mwh, energy, capacity, penalty, net, customer, net - customer);
    }
}

public record MeterRow(string MeterId, DateTime StartsAt, decimal Kw);

public static class MeterCsv
{
    public static (List<MeterRow> Rows, List<string> Rejected) Parse(string text, IReadOnlySet<string> meters)
    {
        var rows = new List<MeterRow>();
        var rejected = new List<string>();
        var seen = new HashSet<(string, DateTime)>();
        var lines = text.Replace("\r", "").Split('\n');
        for (var i = 0; i < lines.Length; i++)
        {
            var line = lines[i].Trim();
            if (line.Length == 0 || line.StartsWith("meter_id", StringComparison.OrdinalIgnoreCase)) continue;
            var f = line.Split(',');
            string? why = null;
            DateTime at = default;
            decimal kw = 0;
            if (f.Length != 3) why = "needs meter_id,starts_at,kw";
            else if (!meters.Contains(f[0].Trim())) why = "unknown meter";
            else if (!DateTime.TryParseExact(f[1].Trim(), "yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture, DateTimeStyles.None, out at) || at.Minute != 0)
                why = "time must be yyyy-MM-dd HH:00";
            else if (!decimal.TryParse(f[2].Trim(), NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out kw) || kw > 100_000)
                why = "kw must be a number from 0 to 100000";
            else if (!seen.Add((f[0].Trim(), at))) why = "same meter and hour twice in this file";

            if (why is null) rows.Add(new(f[0].Trim(), at, kw));
            else rejected.Add($"line {i + 1}: {why}");
        }
        return (rows, rejected);
    }
}

/// <summary>Stand-in for a market operator's registration and availability API. It keys on the request, so a retry is safe.</summary>
public class SimulatedMarket
{
    readonly Dictionary<string, string> _refs = new();
    int _next = 20000;

    public void Reset() { lock (_refs) _refs.Clear(); }

    /// <returns>null when the reply is lost after the market has already recorded the request.</returns>
    public string? Register(string requestKey)
    {
        lock (_refs)
        {
            if (_refs.TryGetValue(requestKey, out var existing)) return existing;
            _refs[requestKey] = $"MKT-{++_next}";
            return null;
        }
    }

    public string Declare() { lock (_refs) return $"AVL-{++_next}"; }
}
