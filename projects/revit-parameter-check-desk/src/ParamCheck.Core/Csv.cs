using System.Text;

namespace ParamCheck;

public static class Csv
{
    // Revit writes schedules tab-separated by default, so the header line picks the delimiter.
    public static List<string[]> Parse(string text)
    {
        var rows = new List<string[]>();
        var delimiter = text.Split('\n')[0].Contains('\t') ? '\t' : ',';
        var row = new List<string>();
        var cell = new StringBuilder();
        var quoted = false;
        for (var i = 0; i < text.Length; i++)
        {
            var c = text[i];
            if (quoted)
            {
                if (c != '"') cell.Append(c);
                else if (i + 1 < text.Length && text[i + 1] == '"') { cell.Append('"'); i++; }
                else quoted = false;
            }
            else if (c == '"' && cell.Length == 0) quoted = true;
            else if (c == delimiter) { row.Add(cell.ToString()); cell.Clear(); }
            else if (c == '\n') End();
            else if (c != '\r') cell.Append(c);
        }
        if (cell.Length > 0 || row.Count > 0) End();
        return rows;

        void End()
        {
            row.Add(cell.ToString());
            cell.Clear();
            if (row.Any(v => v.Length > 0)) rows.Add(row.ToArray());
            row.Clear();
        }
    }

    public static string Write(IEnumerable<IEnumerable<string>> rows) =>
        string.Concat(rows.Select(r => string.Join(",", r.Select(Cell)) + "\n"));

    private static string Cell(string v) =>
        v.IndexOfAny([',', '"', '\n', '\r', '\t']) < 0 ? v : "\"" + v.Replace("\"", "\"\"") + "\"";
}
