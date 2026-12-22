using System.Globalization;
using System.Text.RegularExpressions;

namespace Migration;

public enum Kind { Text, Date, Money, Hcpcs, Code }

public record Column(string Name, Kind Kind, bool Required, string Rule, string Example, string[]? Allowed = null);

public record FileSpec(string Name, string Purpose, Column[] Columns, string? Refers = null)
{
    public string Template => string.Join(",", Columns.Select(c => c.Name)) + "\n" + string.Join(",", Columns.Select(c => c.Example)) + "\n";
}

public record Reject(string File, int Line, string LegacyId, string Column, string Value, string Reason);

public record Row(string LegacyId, string? Parent, Dictionary<string, string> Values, int Line);

public static class Contract
{
    public static readonly FileSpec Patients = new("patients", "One row per patient",
    [
        new("patient_id", Kind.Text, true, "Unique in this file. Keep the old system's id.", "P-10001"),
        new("last_name", Kind.Text, true, "Any text", "Rivera"),
        new("first_name", Kind.Text, true, "Any text", "Ana"),
        new("birth_date", Kind.Date, true, "YYYY-MM-DD or MM/DD/YYYY, not in the future", "1948-03-17"),
        new("payer", Kind.Text, false, "Primary payer name", "Medicare Part B"),
    ]);

    public static readonly FileSpec Orders = new("orders", "One row per equipment or supply order",
    [
        new("order_id", Kind.Text, true, "Unique in this file", "O-50001"),
        new("patient_id", Kind.Text, true, "Must be an accepted row in patients", "P-10001"),
        new("hcpcs", Kind.Hcpcs, true, "One letter and four digits", "E0601"),
        new("ordered_on", Kind.Date, true, "YYYY-MM-DD or MM/DD/YYYY, not in the future", "2025-11-04"),
        new("status", Kind.Code, true, "open, delivered or cancelled", "delivered", ["open", "delivered", "cancelled"]),
    ], "patients");

    public static readonly FileSpec Billing = new("billing", "One row per billed line",
    [
        new("line_id", Kind.Text, true, "Unique in this file", "B-90001"),
        new("order_id", Kind.Text, true, "Must be an accepted row in orders", "O-50001"),
        new("billed", Kind.Money, true, "Dollars, zero or more, at most two decimals", "142.50"),
        new("service_date", Kind.Date, true, "YYYY-MM-DD or MM/DD/YYYY, not in the future", "2025-11-06"),
    ], "orders");

    public static readonly FileSpec[] Files = [Patients, Orders, Billing];

    public static List<string[]> ParseCsv(string text)
    {
        var rows = new List<string[]>();
        var row = new List<string>();
        var cell = new System.Text.StringBuilder();
        var quoted = false;
        for (var i = 0; i < text.Length; i++)
        {
            var c = text[i];
            if (quoted)
            {
                if (c == '"' && i + 1 < text.Length && text[i + 1] == '"') { cell.Append('"'); i++; }
                else if (c == '"') quoted = false;
                else cell.Append(c);
            }
            else if (c == '"') quoted = true;
            else if (c == ',') { row.Add(cell.ToString()); cell.Clear(); }
            else if (c == '\n')
            {
                row.Add(cell.ToString()); cell.Clear();
                if (row.Count > 1 || row[0].Length > 0) rows.Add([.. row]);
                row.Clear();
            }
            else if (c != '\r') cell.Append(c);
        }
        if (cell.Length > 0 || row.Count > 0) { row.Add(cell.ToString()); rows.Add([.. row]); }
        return rows;
    }

    /// Checks one file and returns the transformed rows. `parents` is null when references cannot be checked.
    public static (List<Row> Rows, List<Reject> Rejects, string? FileError) Check(FileSpec spec, string csv, ISet<string>? parents, DateOnly today)
    {
        var lines = ParseCsv(csv);
        var rows = new List<Row>();
        var rejects = new List<Reject>();
        if (lines.Count == 0) return (rows, rejects, "The file is empty.");
        var header = lines[0].Select(h => h.Trim().ToLowerInvariant()).ToList();
        var missing = spec.Columns.Where(c => !header.Contains(c.Name)).Select(c => c.Name).ToList();
        if (missing.Count > 0) return (rows, rejects, $"Missing column(s): {string.Join(", ", missing)}.");

        var seen = new HashSet<string>();
        var idColumn = spec.Columns[0].Name;
        for (var i = 1; i < lines.Count; i++)
        {
            var values = new Dictionary<string, string>();
            Reject? bad = null;
            var id = Cell(lines[i], header.IndexOf(idColumn));
            foreach (var column in spec.Columns)
            {
                var raw = Cell(lines[i], header.IndexOf(column.Name));
                var (value, problem) = Transform(column, raw, today);
                if (problem != null) { bad = new(spec.Name, i + 1, id, column.Name, raw, problem); break; }
                values[column.Name] = value;
            }
            if (bad == null && !seen.Add(id))
                bad = new(spec.Name, i + 1, id, idColumn, id, "This id appears more than once. The first row is kept.");
            var parent = spec.Refers == null ? null : values.GetValueOrDefault(spec.Columns[1].Name);
            if (bad == null && parent != null && parents != null && !parents.Contains(parent))
                bad = new(spec.Name, i + 1, id, spec.Columns[1].Name, parent, $"No accepted row in {spec.Refers} has this id.");
            if (bad != null) rejects.Add(bad);
            else rows.Add(new(id, parent, values, i + 1));
        }
        return (rows, rejects, null);
    }

    static string Cell(string[] line, int i) => i >= 0 && i < line.Length ? line[i].Trim() : "";

    static (string, string?) Transform(Column c, string raw, DateOnly today)
    {
        if (raw.Length == 0) return ("", c.Required ? "Required value is empty." : null);
        switch (c.Kind)
        {
            case Kind.Date:
                if (!DateOnly.TryParseExact(raw, ["yyyy-MM-dd", "MM/dd/yyyy", "M/d/yyyy"], CultureInfo.InvariantCulture, DateTimeStyles.None, out var d))
                    return (raw, "Not a date in YYYY-MM-DD or MM/DD/YYYY.");
                return d > today ? (raw, "Date is in the future.") : (d.ToString("yyyy-MM-dd"), null);
            case Kind.Money:
                var text = raw.Replace("$", "").Replace(",", "");
                if (!decimal.TryParse(text, NumberStyles.AllowDecimalPoint | NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out var m))
                    return (raw, "Not an amount.");
                if (m < 0) return (raw, "Amount is negative.");
                return decimal.Round(m, 2) != m ? (raw, "More than two decimals.") : (m.ToString("0.00", CultureInfo.InvariantCulture), null);
            case Kind.Hcpcs:
                var code = raw.ToUpperInvariant();
                return Regex.IsMatch(code, "^[A-Z][0-9]{4}$") ? (code, null) : (raw, "Not an HCPCS code (one letter, four digits).");
            case Kind.Code:
                var v = raw.ToLowerInvariant();
                return c.Allowed!.Contains(v) ? (v, null) : (raw, $"Unknown code. Use {string.Join(", ", c.Allowed!)}.");
            default:
                return (raw, null);
        }
    }
}
