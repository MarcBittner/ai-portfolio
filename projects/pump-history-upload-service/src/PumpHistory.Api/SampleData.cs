using System.Text.Json;

namespace PumpHistory;

public record Patient(string Id, string DeviceSerial, int Seed);

public static class SampleData
{
    public static readonly Patient[] Patients =
    [
        new("patient-101", "PUMP-000101", 1),
        new("patient-102", "PUMP-000102", 2),
        new("patient-103", "PUMP-000103", 3),
    ];

    public static readonly string[] Scenarios = ["normal", "gap", "new-firmware", "conflict"];

    // Invented history, fixed per patient and day so that a second upload is byte for byte the same.
    public static Upload Build(Patient p, string scenario, DateTimeOffset now)
    {
        var start = new DateTimeOffset(now.UtcDateTime.Date.AddDays(-1), TimeSpan.Zero);
        var rng = new Random(p.Seed);
        var events = new List<object>();
        long seq = 1;
        for (var i = 0; i < 288; i++)
        {
            var at = start.AddMinutes(5 * i);
            var hours = i / 12.0;
            var meals = Bump(hours, 8.5) + Bump(hours, 13) + Bump(hours, 19);
            var glucose = Math.Round(Math.Clamp(105 + 12 * p.Seed + meals * (60 + 15 * p.Seed) - 45 * Bump(hours, 3.5) + rng.Next(-8, 9), 45, 340));
            // Whole tenths of mmol/L, so the same reading sent in either unit converts to the same value.
            glucose = Math.Round(Math.Round(glucose / Rules.MmolToMgdl, 1) * Rules.MmolToMgdl);
            var mmol = scenario == "new-firmware" && i >= 144;
            events.Add(mmol
                ? new { seq = seq++, type = "cgm", at, value = Math.Round(glucose / Rules.MmolToMgdl, 1), unit = "mmol/L" }
                : (object)new { seq = seq++, type = "cgm", at, value = glucose, unit = "mg/dL" });
            if (i is 96 or 150 or 222) events.Add(new { seq = seq++, type = "bolus", at, value = 3.5 + p.Seed * 0.5 });
            if (i == 40) events.Add(new { seq = seq++, type = "alarm", at, value = 1 });
        }
        var json = events.Select(e => JsonSerializer.SerializeToElement(e, Json.Web)).ToList();
        if (scenario == "gap") json.RemoveRange(100, 60);
        if (scenario == "conflict")
            json[0] = JsonSerializer.SerializeToElement(new { seq = 1, type = "cgm", at = start, value = 399, unit = "mg/dL" });
        return new(p.DeviceSerial, p.Id, json);
    }

    static double Bump(double hour, double at) => Math.Exp(-Math.Pow(hour - at - 0.7, 2) / 1.2);
}
