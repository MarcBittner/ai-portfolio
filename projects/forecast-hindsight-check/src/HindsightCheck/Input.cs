using System.Globalization;
using System.Text.RegularExpressions;

namespace HindsightCheck;

/// <summary>One row of a backtest: at this moment, for this hour, it used this value from this run.</summary>
public sealed record Claim(string Station, DateTime Decision, DateTime Valid, DateTime Init, double Value);

public static partial class Input
{
    public const int MaxRows = 500;
    static readonly string[] Columns = ["station", "decision_time", "valid_time", "init_time", "value"];

    [GeneratedRegex(@"(Z|[+-]\d{2}:?\d{2})$", RegexOptions.IgnoreCase)]
    private static partial Regex HasZone();

    [GeneratedRegex(@"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")]
    private static partial Regex YearFirst();

    public static bool TryTime(string? text, out DateTime utc, out string error)
    {
        (utc, error) = (default, "");
        text = text?.Trim() ?? "";
        if (!YearFirst().IsMatch(text) || !DateTime.TryParse(text, CultureInfo.InvariantCulture, DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal, out utc))
            error = $"'{Cut(text)}' is not a time. Write it like 2026-03-04T09:00Z.";
        else if (!HasZone().IsMatch(text))
            error = $"'{Cut(text)}' has no time zone. Add Z for UTC.";
        return error == "";
    }

    public static DateTime Time(string? text) => TryTime(text, out var t, out var error) ? t : throw new BadInput(error);

    public static string Clock(string? clock) => clock is null or "received" ? "received" : clock == "published" ? clock
        : throw new BadInput("The clock is either 'received' or 'published'.");

    public static string Variable(string? v) => v is null ? Variables.Wind : Variables.Known(v) ? v
        : throw new BadInput($"The variable is either '{Variables.Wind}' or '{Variables.Temp}'.");

    static string Cut(string s) => s.Length > 40 ? s[..40] + "..." : s;

    /// <summary>Reads pasted rows. Either every line is good or every bad line is named.</summary>
    public static List<Claim> Csv(string? csv)
    {
        var lines = (csv ?? "").Split('\n').Select((text, i) => (Text: text.Trim().TrimStart('\uFEFF'), No: i + 1)).Where(l => l.Text != "").ToList();
        if (lines.Count == 0) throw new BadInput("Paste at least one row.");
        var head = lines[0].Text.ToLowerInvariant().Split(',').Select(c => c.Trim().Trim('"')).ToList();
        var at = Columns.Select(c => head.IndexOf(c)).ToArray();
        if (at.Contains(-1))
            throw new BadInput($"The first line must name the columns: {string.Join(",", Columns)}. Missing: " +
                string.Join(", ", Columns.Where((_, i) => at[i] < 0)) + ".");
        if (lines.Count == 1) throw new BadInput("There is a header but no rows.");
        if (lines.Count - 1 > MaxRows) throw new BadInput($"{lines.Count - 1} rows is too many for this demo. The limit is {MaxRows}.");

        var claims = new List<Claim>();
        var errors = new List<string>();
        foreach (var (text, no) in lines.Skip(1))
        {
            var cells = text.Split(',').Select(c => c.Trim().Trim('"')).ToArray();
            void Bad(string why) => errors.Add($"Line {no}: {why}");
            if (cells.Length < head.Count) { Bad($"{cells.Length} values, {head.Count} expected."); continue; }
            var station = SampleData.Stations.FirstOrDefault(s => s.Id.Equals(cells[at[0]], StringComparison.OrdinalIgnoreCase));
            if (station is null) { Bad($"no station '{Cut(cells[at[0]])}'. Use {string.Join(", ", SampleData.Stations.Select(s => s.Id))}."); continue; }
            if (!TryTime(cells[at[1]], out var decision, out var e1)) { Bad("decision_time " + e1); continue; }
            if (!TryTime(cells[at[2]], out var valid, out var e2)) { Bad("valid_time " + e2); continue; }
            if (!TryTime(cells[at[3]], out var init, out var e3)) { Bad("init_time " + e3); continue; }
            if (!double.TryParse(cells[at[4]], NumberStyles.Float, CultureInfo.InvariantCulture, out var value) || !double.IsFinite(value))
            { Bad($"value '{Cut(cells[at[4]])}' is not a number."); continue; }
            if (Math.Abs(value) > 1000) { Bad($"value '{Cut(cells[at[4]])}' is no wind speed or temperature."); continue; }
            if (valid <= decision) { Bad("valid_time is not after decision_time, so there is nothing to forecast."); continue; }
            if (init > valid) { Bad("init_time is after valid_time."); continue; }
            if (valid.Ticks % TimeSpan.TicksPerHour != 0) { Bad("valid_time must be on the hour."); continue; }
            claims.Add(new(station.Id, decision, valid, init, value));
        }
        if (errors.Count > 0)
            throw new BadInput([.. errors.Take(10), .. errors.Count > 10 ? [$"and {errors.Count - 10} more lines."] : Array.Empty<string>()]);
        return claims;
    }
}
