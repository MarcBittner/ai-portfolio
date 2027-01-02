using ColumnProof;

namespace ColumnProof.Tests;

using Row = Dictionary<string, string>;

/// <summary>A small partner with one key, one status and two loaded fields.</summary>
static class Make
{
    public static readonly PartnerConfig Config = new("p", "ID", "STATUS", "C",
    [
        new("ID", "id", "String"),
        new("DAY", "day", "DateTime"),
        new("STATUS", "status", "String"),
    ]);

    public static string Day(int n) => new DateOnly(2026, 1, 1).AddDays(n).ToString("yyyy-MM-dd");

    public static Table Records(int n) => new(["id", "day", "status"],
        Enumerable.Range(0, n).Select(i => new Row { ["id"] = "R" + i, ["day"] = Day(i), ["status"] = "P" }).ToList());

    /// <summary>A file with the given new date columns; each takes the row number and returns a day number.</summary>
    public static Table File(int n, Func<int, string> status, params (string Name, Func<int, int> Day)[] columns) => new(
        ["ID", .. columns.Select(c => c.Name), "STATUS"],
        Enumerable.Range(0, n).Select(i =>
        {
            var row = new Row { ["ID"] = "R" + i, ["STATUS"] = status(i) };
            foreach (var (name, day) in columns) row[name] = Day(day(i));
            return row;
        }).ToList());

    public static Table File(int n, params (string Name, Func<int, int> Day)[] columns) => File(n, _ => "F", columns);

    public static FieldCheck DayField(Table file, int records = 100) =>
        Comparison.Check(Config, Records(records), file).Fields.Single(f => f.Field == "day");
}
