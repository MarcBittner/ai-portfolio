namespace SliceCutover.Domain;

/// <summary>One row as one database holds it. Touched: its values are not the ones the relay last wrote.</summary>
public sealed record RowImage(string Key, long Version, IReadOnlyDictionary<string, string> Values, bool Touched = false);

public enum RowState { InStep, NotArrived, DoesNotFit, ChangedBehind }

public sealed record RowFinding(string Key, RowState State, string Detail);

public static class Reconcile
{
    /// <summary>
    /// Compares the owner's rows with the copy's. The version says whether a change is still on its way;
    /// a different value under the same version means somebody wrote to the copy directly.
    /// </summary>
    public static IReadOnlyList<RowFinding> Compare(IEnumerable<RowImage> owner, IEnumerable<RowImage> copy, IReadOnlyList<Db2Column> columns, bool copyIsDb2 = true)
    {
        var copies = copy.ToDictionary(r => r.Key);
        var findings = new List<RowFinding>();
        foreach (var row in owner)
        {
            copies.Remove(row.Key, out var other);
            findings.Add(One(row, other, columns, copyIsDb2));
        }
        findings.AddRange(copies.Values.Select(r => new RowFinding(r.Key, RowState.ChangedBehind, $"Only in {Place(copyIsDb2)}: the owner of the writes has never seen this row")));
        return findings;
    }

    static RowFinding One(RowImage row, RowImage? other, IReadOnlyList<Db2Column> columns, bool copyIsDb2)
    {
        var name = copyIsDb2 ? "DB2" : "new database";
        var place = Place(copyIsDb2);
        var different = other is null ? [] : columns.Where(c => !Db2.Same(c, row.Values[c.Name], other.Values[c.Name])).ToList();
        string Differences() => string.Join(", ", different.Select(c => $"{c.Name} {Show(row.Values[c.Name])} ({name}: {Show(other!.Values[c.Name])})"));

        if (other is { Touched: true }) return new(row.Key, RowState.ChangedBehind, $"Changed directly in {place}: " + (different.Count > 0 ? Differences() : "same values now"));
        if (other is not null && other.Version > row.Version)
            return new(row.Key, RowState.ChangedBehind, $"The row in {place} is ahead: version {other.Version}, the owner of the writes has {row.Version}");
        if (other is not null && other.Version == row.Version)
            return different.Count == 0 ? new(row.Key, RowState.InStep, "") : new(row.Key, RowState.ChangedBehind, "Same version, other values: " + Differences());

        var reasons = copyIsDb2 ? columns.Select(c => Db2.WhyNotFit(c, row.Values[c.Name])).OfType<string>().ToList() : [];
        if (reasons.Count > 0) return new(row.Key, RowState.DoesNotFit, string.Join("; ", reasons));
        return new(row.Key, RowState.NotArrived, other is null ? $"This row is missing in {place}"
            : $"Version {row.Version} has not arrived, {place} has version {other.Version}" + (different.Count > 0 ? ": " + Differences() : ""));
    }

    static string Place(bool copyIsDb2) => copyIsDb2 ? "DB2" : "the new database";

    static string Show(string v) => v.Length == 0 ? "blank" : v.Length > 40 ? v[..40] + "..." : v;
}
