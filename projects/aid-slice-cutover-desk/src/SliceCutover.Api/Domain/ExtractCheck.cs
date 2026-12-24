using System.Text;

namespace SliceCutover.Domain;

public sealed record ExtractResult(bool Open, int Rows, int InStep, IReadOnlyList<Check> Checks, IReadOnlyList<RowFinding> Findings, string? MoneyColumn, decimal? OldTotal, decimal? NewTotal);

/// <summary>The switch-back gate on the reader's own rows: the new side owns, the old table is the copy.</summary>
public static class ExtractCheck
{
    public const int MaxRows = 2000, MaxFindings = 200;

    public static ExtractResult Run(string? columns, string? oldCsv, string? newCsv)
    {
        var ddl = Db2.ParseColumns(columns ?? "");
        if (ddl.Count > 40) throw new InputError("At most 40 columns at a time.");
        var old = Rows("old table", oldCsv, ddl);
        var @new = Rows("new table", newCsv, ddl);
        var all = Reconcile.Compare(@new, old, ddl);
        var gate = Gate.ToOld(all, relayUp: true);
        var money = ddl.FirstOrDefault(c => c.Type == Db2Type.Decimal)?.Name;
        return new(gate.Open, all.Count, all.Count(f => f.State == RowState.InStep), [.. gate.Checks.Where(c => c.Id != "relay")],
            [.. all.Where(f => f.State != RowState.InStep).Take(MaxFindings)], money, Total(old, money), Total(@new, money));
    }

    static decimal? Total(IReadOnlyList<RowImage> rows, string? column)
        => column is null || rows.Any(r => Math.Abs(Db2.Number(r.Values[column]) ?? decimal.MaxValue) > 1e18m) ? null : rows.Sum(r => Db2.Number(r.Values[column])!.Value);

    static IReadOnlyList<RowImage> Rows(string name, string? csv, IReadOnlyList<Db2Column> columns)
    {
        var lines = Parse(csv ?? "", name);
        if (lines.Count == 0) throw new InputError($"The {name} is empty. The first line names the columns: key,version,...");
        var header = lines[0].Select(h => h.Trim()).ToList();
        int Position(string column) => header.FindIndex(h => h.Equals(column, StringComparison.OrdinalIgnoreCase)) is >= 0 and var i ? i
            : throw new InputError($"The {name} has no column \"{column}\" in its first line.");
        int key = Position("key"), version = Position("version");
        var positions = columns.Select(c => (c.Name, At: Position(c.Name))).ToList();
        if (lines.Count - 1 > MaxRows) throw new InputError($"The {name} has {lines.Count - 1} rows, this check takes {MaxRows}.");
        var seen = new HashSet<string>();
        var rows = new List<RowImage>();
        foreach (var (cells, number) in lines.Skip(1).Select((l, i) => (l, i + 2)))
        {
            if (cells.Count != header.Count) throw new InputError($"The {name}, line {number}: {cells.Count} values under {header.Count} column names.");
            var id = cells[key].Trim();
            if (id.Length == 0) throw new InputError($"The {name}, line {number}: the key is blank.");
            if (!seen.Add(id)) throw new InputError($"The {name}, line {number}: the key {id} is there twice.");
            if (!long.TryParse(cells[version].Trim(), System.Globalization.NumberStyles.None, null, out var v))
                throw new InputError($"The {name}, line {number}: the version \"{cells[version]}\" is not a whole number.");
            rows.Add(new(id, v, positions.ToDictionary(p => p.Name, p => cells[p.At])));
        }
        return rows;
    }

    static List<List<string>> Parse(string csv, string name)
    {
        var lines = new List<List<string>>();
        var line = new List<string>();
        var cell = new StringBuilder();
        var quoted = false;
        void EndLine()
        {
            line.Add(cell.ToString());
            cell.Clear();
            if (line.Count > 1 || line[0].Trim().Length > 0) lines.Add(line);
            line = [];
        }
        for (var i = 0; i < csv.Length; i++)
        {
            var c = csv[i];
            if (quoted)
            {
                if (c != '"') cell.Append(c);
                else if (i + 1 < csv.Length && csv[i + 1] == '"') { cell.Append('"'); i++; }
                else quoted = false;
            }
            else if (c == '"' && cell.Length == 0) quoted = true;
            else if (c == ',') { line.Add(cell.ToString()); cell.Clear(); }
            else if (c == '\n') EndLine();
            else if (c != '\r' && c != '\uFEFF') cell.Append(c);
        }
        if (quoted) throw new InputError($"The {name} has a quote that never closes.");
        EndLine();
        return lines;
    }
}
