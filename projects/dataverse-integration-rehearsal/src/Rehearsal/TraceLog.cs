using System.Globalization;
using System.Text;

namespace Rehearsal;

public sealed record StepTime(string Step, string Message, double AverageMs, int Runs);
public sealed record LogReading(double MeanMs, double P90Ms, int Saves, int BulkSavesSkipped, int AsyncSkipped, int NestedSkipped, List<StepTime> Steps);
public sealed class LogProblem(string message) : Exception(message);

/// <summary>Reads an exported plug-in trace log and works out the synchronous plug-in time of one saved row.</summary>
public static class TraceLog
{
    static readonly Dictionary<string, string[]> Columns = new()
    {
        ["typename"] = ["typename"],
        ["messagename"] = ["messagename", "message"],
        ["primaryentity"] = ["primaryentity"],
        ["mode"] = ["mode"],
        ["depth"] = ["depth"],
        ["correlationid"] = ["correlationid"],
        ["performanceexecutionduration"] = ["performanceexecutionduration", "executionduration"],
    };

    sealed record Line(string Step, string Message, int Depth, string Save, double Ms);

    public static LogReading Read(string csv, string table)
    {
        var rows = Parse(csv);
        if (rows.Count == 0) throw new LogProblem("The log is empty.");
        var head = rows[0].Cells.Select(c => new string(c.Where(char.IsLetter).ToArray()).ToLowerInvariant()).ToList();
        var at = Columns.ToDictionary(c => c.Key, c => head.FindIndex(h => c.Value.Contains(h)));
        var absent = at.Where(x => x.Value < 0).Select(x => x.Key).ToList();
        if (absent.Count > 0) throw new LogProblem($"The first line has no column {string.Join(", ", absent)}.");

        var lines = new List<Line>();
        int background = 0, other = 0;
        foreach (var (number, cells) in rows.Skip(1))
        {
            string Cell(string name) => at[name] < cells.Count ? cells[at[name]].Trim() : "";
            if (!Cell("primaryentity").Equals(table, StringComparison.OrdinalIgnoreCase)) { other++; continue; }
            var mode = Cell("mode").ToLowerInvariant();
            if (mode is "1" or "asynchronous") { background++; continue; }
            if (mode is not ("0" or "synchronous")) throw new LogProblem($"Mode on line {number} is neither Synchronous nor Asynchronous.");
            if (!double.TryParse(Cell("performanceexecutionduration").Replace(",", ""), NumberStyles.AllowDecimalPoint, CultureInfo.InvariantCulture, out var ms) || !double.IsFinite(ms)
                || !int.TryParse(Cell("depth"), out var depth))
                throw new LogProblem($"Duration and depth on line {number} must be numbers of 0 or more.");
            if (Cell("correlationid") == "") throw new LogProblem($"Line {number} has no correlation ID.");
            lines.Add(new(Cell("typename"), Cell("messagename"), depth, Cell("correlationid"), ms));
        }
        if (lines.Count == 0)
            throw new LogProblem($"No synchronous step on {table} in this log ({other} lines on other tables, {background} in the background).");

        int nested = 0, bulk = 0;
        var saves = new List<double>();
        var kept = new List<Line>();
        foreach (var save in lines.GroupBy(l => l.Save))
        {
            // A step at a deeper level ran inside an outer step, whose duration already contains it.
            var outer = save.Min(l => l.Depth);
            var top = save.Where(l => l.Depth == outer).ToList();
            nested += save.Count() - top.Count;
            if (top.GroupBy(l => (l.Step, l.Message)).Any(g => g.Count() > 1)) { bulk++; continue; }
            saves.Add(top.Sum(l => l.Ms));
            kept.AddRange(top);
        }
        if (saves.Count == 0) throw new LogProblem("Every save in this log looks like a bulk save. Use a log of rows saved one at a time.");
        saves.Sort();
        var steps = kept.GroupBy(l => (l.Step, l.Message))
            .Select(g => new StepTime(g.Key.Step, g.Key.Message, Math.Round(g.Average(l => l.Ms), 1), g.Count()))
            .OrderByDescending(s => s.AverageMs * s.Runs).ToList();
        return new(Math.Round(saves.Average(), 1), saves[(int)Math.Ceiling(saves.Count * 0.9) - 1], saves.Count, bulk, background, nested, steps);
    }

    static List<(int Number, List<string> Cells)> Parse(string text)
    {
        var first = text.TrimStart('\uFEFF', '\r', '\n', ' ').Split('\n')[0];
        var separator = first.Contains('\t') ? '\t' : first.Contains(';') ? ';' : ',';
        var rows = new List<(int, List<string>)>();
        var cells = new List<string>();
        var cell = new StringBuilder();
        var quoted = false;
        int line = 1, start = 1;
        void End()
        {
            cells.Add(cell.ToString());
            cell.Clear();
            if (cells.Any(c => c.Trim() is not ("" or "\uFEFF"))) rows.Add((start, cells));
            cells = [];
        }
        for (var i = 0; i < text.Length; i++)
        {
            var c = text[i];
            if (c == '\n') line++;
            if (quoted)
            {
                if (c != '"') cell.Append(c);
                else if (i + 1 < text.Length && text[i + 1] == '"') { cell.Append('"'); i++; }
                else quoted = false;
            }
            else if (c == '"') quoted = true;
            else if (c == separator) { cells.Add(cell.ToString()); cell.Clear(); }
            else if (c == '\n') { End(); start = line; }
            else if (c != '\r') cell.Append(c);
        }
        if (quoted) throw new LogProblem($"The quote opened on line {start} is never closed.");
        End();
        return rows;
    }
}
