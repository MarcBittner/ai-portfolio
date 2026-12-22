using System.Text.Json;

namespace PumpHistory;

public record Upload(string DeviceSerial, string PatientId, IReadOnlyList<JsonElement> Events);

public record PumpEvent(long Seq, string Type, DateTimeOffset At, double Value);

public record Parsed(IReadOnlyList<PumpEvent> Events, string? Error);

public record Gap(long FromSeq, long ToSeq, DateTimeOffset After, DateTimeOffset Before)
{
    public long Missing => ToSeq - FromSeq + 1;
}

public record TimeInRange(int Readings, double CoveragePercent, bool Enough,
    double? Below, double? InRange, double? Above, double? Mean);

public static class Rules
{
    public const double LowMgdl = 70, HighMgdl = 180, MinCoveragePercent = 70, MmolToMgdl = 18.0182;
    public const int MaxEventsPerUpload = 2000, ReadingMinutes = 5;
    static readonly TimeSpan ClockTolerance = TimeSpan.FromMinutes(10);

    // All or nothing: one bad record rejects the batch so that history is never half stored.
    public static Parsed Parse(Upload upload, int parserVersion, DateTimeOffset now)
    {
        var events = new List<PumpEvent>(upload.Events.Count);
        for (var i = 0; i < upload.Events.Count; i++)
        {
            var e = upload.Events[i];
            Parsed Fail(string why) => new([], $"record {i + 1}: {why}");
            if (e.ValueKind != JsonValueKind.Object) return Fail("not an object");
            if (!e.TryGetProperty("seq", out var s) || !s.TryGetInt64(out var seq) || seq < 1) return Fail("seq must be a positive whole number");
            var type = e.TryGetProperty("type", out var t) && t.ValueKind == JsonValueKind.String ? t.GetString()! : "";
            if (type is not ("cgm" or "bolus" or "basal" or "alarm")) return Fail($"unknown type '{type}'");
            if (!e.TryGetProperty("at", out var a) || a.ValueKind != JsonValueKind.String || !a.TryGetDateTimeOffset(out var at)) return Fail("at must be an ISO 8601 time with offset");
            if (at > now + ClockTolerance) return Fail("time is in the future, check the pump clock");
            if (!e.TryGetProperty("value", out var v) || v.ValueKind != JsonValueKind.Number) return Fail("value must be a number");
            var value = v.GetDouble();
            if (type == "cgm")
            {
                var unit = e.TryGetProperty("unit", out var u) && u.ValueKind == JsonValueKind.String ? u.GetString() : "mg/dL";
                if (unit == "mmol/L" && parserVersion >= 2) value = Math.Round(value * MmolToMgdl);
                else if (unit != "mg/dL") return Fail($"unit '{unit}' is not supported by parser v{parserVersion}");
                if (value is < 20 or > 600) return Fail($"glucose {value} mg/dL is outside the sensor range 20 to 600");
            }
            else if (value is < 0 or > 100) return Fail($"{type} value {value} is outside 0 to 100");
            events.Add(new PumpEvent(seq, type, at.ToUniversalTime(), value));
        }
        return events.Select(e => e.Seq).Distinct().Count() == events.Count
            ? new(events, null) : new([], "the batch repeats a sequence number");
    }

    public static TimeInRange Summarise(IReadOnlyList<(DateTimeOffset At, double Mgdl)> readings)
    {
        if (readings.Count == 0) return new(0, 0, false, null, null, null, null);
        var span = readings.Max(r => r.At) - readings.Min(r => r.At);
        var expected = (int)Math.Round(span.TotalMinutes / ReadingMinutes) + 1;
        // A span shorter than a day is measured against a full day, so a few readings never look complete.
        expected = Math.Max(expected, 24 * 60 / ReadingMinutes);
        var coverage = Math.Round(Math.Min(100, 100.0 * readings.Count / expected), 1);
        if (coverage < MinCoveragePercent) return new(readings.Count, coverage, false, null, null, null, null);
        double Share(Func<double, bool> pick) => Math.Round(100.0 * readings.Count(r => pick(r.Mgdl)) / readings.Count, 1);
        return new(readings.Count, coverage, true, Share(v => v < LowMgdl), Share(v => v is >= LowMgdl and <= HighMgdl),
            Share(v => v > HighMgdl), Math.Round(readings.Average(r => r.Mgdl)));
    }
}
