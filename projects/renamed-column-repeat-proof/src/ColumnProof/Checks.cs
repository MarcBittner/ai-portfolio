namespace ColumnProof;

/// <summary>The two checks in common use that the count compares against. Both return field to column, or null to hold.</summary>
public static class Checks
{
    public const double LeastLikeness = 0.5;

    /// <summary>Every configured column is there and its values have the configured type. Order and extra columns do not matter.</summary>
    public static Dictionary<string, string>? Layout(PartnerConfig config, Table file) =>
        config.Mappings.All(m => file.Columns.Contains(m.Column) && Table.Fits(file.TypeOf(m.Column, config.DateFormat), m.Type))
            ? config.Compared.ToDictionary(m => m.Field, m => m.Column)
            : null;

    /// <summary>As above, but a missing column is replaced by the unused column of the same type with the closest name.</summary>
    public static Dictionary<string, string>? ClosestName(PartnerConfig config, Table file)
    {
        var used = config.Mappings.Select(m => m.Column).Where(file.Columns.Contains).ToHashSet();
        var result = new Dictionary<string, string>();
        foreach (var m in config.Mappings)
        {
            var column = file.Columns.Contains(m.Column) ? m.Column : Closest(config, file, m, used);
            if (column is null || !Table.Fits(file.TypeOf(column, config.DateFormat), m.Type)) return null;
            used.Add(column);
            if (m.Column != config.Key && m.Column != config.StatusColumn) result[m.Field] = column;
        }
        return result;
    }

    public static string? Closest(PartnerConfig config, Table file, Mapping m, ISet<string> used) => file.Columns
        .Where(c => !used.Contains(c) && Table.Fits(file.TypeOf(c, config.DateFormat), m.Type))
        .Select(c => (Column: c, Likeness: Likeness(m.Column, c)))
        .Where(c => c.Likeness >= LeastLikeness)
        .OrderByDescending(c => c.Likeness)
        .Select(c => c.Column)
        .FirstOrDefault();

    /// <summary>One minus the edit distance over the longer length.</summary>
    public static double Likeness(string a, string b)
    {
        var row = Enumerable.Range(0, b.Length + 1).ToArray();
        for (var i = 1; i <= a.Length; i++)
        {
            var diagonal = row[0];
            row[0] = i;
            for (var j = 1; j <= b.Length; j++)
                (diagonal, row[j]) = (row[j], Math.Min(Math.Min(row[j] + 1, row[j - 1] + 1), diagonal + (a[i - 1] == b[j - 1] ? 0 : 1)));
        }
        return 1 - (double)row[b.Length] / Math.Max(a.Length, b.Length);
    }
}
