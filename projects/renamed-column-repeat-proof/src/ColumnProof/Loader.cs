using System.Globalization;

namespace ColumnProof;

using Row = Dictionary<string, string>;

public sealed record LoadResult(Table Records, int Added, int Updated);

/// <summary>Writes a file into the held records by record number: all rows or none, and never a second copy.</summary>
public static class Loader
{
    public static LoadResult Load(PartnerConfig config, Table records, Table file, IReadOnlyDictionary<string, string> columns)
    {
        var key = config.KeyMapping.Field;
        var mappings = config.Mappings.Select(m => m with { Column = columns.GetValueOrDefault(m.Field, m.Column) }).ToList();

        // Every row is read and checked before any row is written.
        var incoming = file.Rows.Select((row, n) => mappings.ToDictionary(m => m.Field, m =>
        {
            var value = row[m.Column];
            var readable = m.Type switch
            {
                "DateTime" => DateOnly.TryParseExact(value, config.DateFormat, CultureInfo.InvariantCulture, DateTimeStyles.None, out _),
                "Decimal" => decimal.TryParse(value, NumberStyles.Number, CultureInfo.InvariantCulture, out _),
                _ => value.Length > 0,
            };
            return readable ? value : throw new FormatException($"Row {n + 2}, column {m.Column}: '{value}' cannot be read. Nothing was loaded.");
        })).ToList();

        var result = records.Rows.Select(r => new Row(r)).ToList();
        var at = result.Select((row, i) => (row, i)).ToDictionary(p => p.row[key], p => p.i);
        var (added, updated) = (0, 0);
        foreach (var row in incoming)
        {
            if (!at.TryGetValue(row[key], out var i))
            {
                at[row[key]] = result.Count;
                result.Add(row);
                added++;
            }
            else if (mappings.Any(m => !Table.Same(result[i][m.Field], row[m.Field], m.Type)))
            {
                result[i] = row;
                updated++;
            }
        }
        return new LoadResult(records with { Rows = result }, added, updated);
    }
}
