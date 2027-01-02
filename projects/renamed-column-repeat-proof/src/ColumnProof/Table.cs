using System.Globalization;

namespace ColumnProof;

using Row = Dictionary<string, string>;

public sealed record Table(IReadOnlyList<string> Columns, IReadOnlyList<Row> Rows)
{
    /// <summary>The files here hold no quoted or embedded commas; a row of the wrong width is refused whole.</summary>
    public static Table Read(string path)
    {
        var lines = File.ReadAllLines(path).Where(l => l.Length > 0).ToList();
        var columns = lines[0].Split(',');
        var rows = lines.Skip(1).Select((line, n) =>
        {
            var cells = line.Split(',');
            if (cells.Length != columns.Length) throw new FormatException($"Row {n + 2} has {cells.Length} values, the first line names {columns.Length}.");
            return columns.Zip(cells).ToDictionary(p => p.First, p => p.Second);
        }).ToList();
        return new Table(columns, rows);
    }

    public string TypeOf(string column, string dateFormat)
    {
        var values = Rows.Select(r => r[column]).Where(v => v.Length > 0).ToList();
        if (values.All(v => DateOnly.TryParseExact(v, dateFormat, CultureInfo.InvariantCulture, DateTimeStyles.None, out _))) return "DateTime";
        return values.All(v => decimal.TryParse(v, NumberStyles.Number, CultureInfo.InvariantCulture, out _)) ? "Decimal" : "String";
    }

    public static bool Fits(string columnType, string fieldType) => fieldType == "String" || columnType == fieldType;

    public static bool Same(string held, string sent, string type) =>
        type == "Decimal" && decimal.TryParse(held, CultureInfo.InvariantCulture, out var a) && decimal.TryParse(sent, CultureInfo.InvariantCulture, out var b)
            ? a == b
            : held == sent;
}
