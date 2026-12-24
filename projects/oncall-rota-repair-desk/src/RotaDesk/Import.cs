using System.Globalization;
using System.Text;

namespace RotaDesk;

/// <summary>Reads a team and its agreements as pasted from a spreadsheet, tab or comma separated, with a header row.</summary>
public static class Import
{
    public static (Plan? Plan, List<string> Errors) Read(string team, string agreements, DateOnly start, int weeks, double budget, Plan like)
    {
        var errors = new List<string>();
        var apps = Rows(agreements, "Agreements", ["app", "response"], errors).Select(r => new App
        {
            Name = r.Text("app"), Client = r.Text("client"), Stack = r.Text("stack"), ResponseMinutes = Response(r),
            DayCalls = r.Number("day calls", 1), NightCalls = r.Number("night calls", 0.5), HoursPerCall = r.Number("hours per call", 2),
        }).ToList();
        var people = Rows(team, "Team", ["name", "time zone", "can fix"], errors).Select(r =>
        {
            var contractor = r.Text("employment").StartsWith("contract", StringComparison.OrdinalIgnoreCase);
            return new Engineer
            {
                Name = r.Text("name"), Employment = contractor ? "contractor" : "employee", Zone = r.Text("time zone"),
                CanFix = r.List("can fix"), Learning = r.List("learning"),
                Window = r.Text("allowed hours") is { Length: > 0 } w ? w.Replace(" ", "") : "any",
                MaxWeeks = (int)r.Number("max weeks", 2), MaxNightWeeks = (int)r.Number("max night weeks", contractor ? 0 : 1),
                HoursLimit = r.Number("hours limit", 160), SupportHours = r.Number("support hours", 0), ProjectHours = r.Number("project hours", 0),
                StandbyPerWeek = r.Number("standby per week", 0), HourlyRate = r.Number("hourly rate", 0), LoadBefore = r.Number("load before", 0),
                OnCallWeekBefore = r.Text("on call week before").StartsWith("y", StringComparison.OrdinalIgnoreCase),
                Away = [.. r.List("away").Select(r.Leave).OfType<Away>()],
            };
        }).ToList();
        if (errors.Count > 0) return (null, [.. errors.Take(12)]);
        var plan = new Plan
        {
            Start = start, Weeks = weeks, Budget = budget, DeskZone = like.DeskZone, HandoverTime = like.HandoverTime, HandoverZone = like.HandoverZone, Team = people, Apps = apps,
            Rota = [.. Enumerable.Range(0, Math.Clamp(weeks, 0, Validate.MaxWeeks)).Select(_ => new RotaWeek(new(), new()))],
        };
        errors = Validate.Plan(plan);
        return errors.Count > 0 ? (null, errors) : (plan, []);
    }

    static int Response(Row r)
    {
        var text = r.Text("response").ToLowerInvariant();
        if (text.StartsWith("bus")) return 0;
        if (int.TryParse(text.Split(' ')[0], out var m) && m is 0 or 15 or 60) return m;
        r.Fail($"response \"{Validate.Short(text)}\" must be 15, 60 or business hours");
        return 0;
    }

    sealed class Row(string table, int line, Dictionary<string, string> cells, List<string> errors)
    {
        public void Fail(string what) => errors.Add($"{table}, line {line}: {what}.");
        public string Text(string column) => cells.GetValueOrDefault(column, "").Trim();
        public List<string> List(string column) => [.. Text(column).Split(';', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).Distinct()];
        public double Number(string column, double otherwise)
        {
            var text = Text(column);
            if (text == "") return otherwise;
            if (double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out var v) && double.IsFinite(v) && Math.Abs(v) < 1e8) return v;
            Fail($"{column} \"{Validate.Short(text)}\" is not a number");
            return 0;
        }
        public Away? Leave(string text)
        {
            var ends = text.Split("..");
            if (ends.Length <= 2 && DateOnly.TryParseExact(ends[0].Trim(), "yyyy-MM-dd", out var a) && DateOnly.TryParseExact(ends[^1].Trim(), "yyyy-MM-dd", out var b)) return new(a, b);
            Fail($"away \"{Validate.Short(text)}\" must look like 2027-03-08..2027-03-12");
            return null;
        }
    }

    static List<Row> Rows(string text, string table, string[] needed, List<string> errors)
    {
        var lines = text.Replace("\r", "").Split('\n');
        var head = Array.FindIndex(lines, l => l.Trim().Length > 0);
        if (head < 0) { errors.Add($"{table}: paste a header row and at least one line."); return []; }
        var tab = lines[head].Contains('\t') ? '\t' : ',';
        var columns = Cells(lines[head], tab).Select(c => c.Trim().ToLowerInvariant()).ToList();
        var missing = needed.Where(n => !columns.Contains(n)).ToList();
        if (missing.Count > 0) { errors.Add($"{table}: the header row has no column named {string.Join(" or ", missing.Select(m => $"\"{m}\""))}."); return []; }
        var rows = new List<Row>();
        for (var i = head + 1; i < lines.Length; i++)
        {
            if (lines[i].Trim().Length == 0) continue;
            var cells = Cells(lines[i], tab);
            if (cells.Count > columns.Count) { errors.Add($"{table}, line {i + 1}: {cells.Count} cells under {columns.Count} headers. Separate lists with semicolons."); continue; }
            var map = new Dictionary<string, string>();
            for (var c = 0; c < cells.Count; c++) map[columns[c]] = cells[c];
            rows.Add(new(table, i + 1, map, errors));
        }
        return rows;
    }

    static List<string> Cells(string line, char separator)
    {
        var cells = new List<string>();
        var cell = new StringBuilder();
        var quoted = false;
        for (var i = 0; i < line.Length; i++)
        {
            var c = line[i];
            if (c == '"') { if (quoted && i + 1 < line.Length && line[i + 1] == '"') { cell.Append('"'); i++; } else quoted = !quoted; }
            else if (c == separator && !quoted) { cells.Add(cell.ToString()); cell.Clear(); }
            else cell.Append(c);
        }
        cells.Add(cell.ToString());
        return cells;
    }
}
