namespace ParamCheck;

public record Change(long ElementId, string Parameter, string Old, string New);

public enum Decision { Apply, AlreadyDone, Stale }

public static class Changes
{
    public static readonly string[] Header = ["ElementId", "Parameter", "Old", "New"];
    public static readonly string[] Parameters = ["Mark", "TypeName", "FireRating"];

    // A value edited after the export was taken is never overwritten.
    public static Decision Decide(string current, Change change) =>
        current == change.New ? Decision.AlreadyDone
        : current == change.Old ? Decision.Apply
        : Decision.Stale;

    public static string Write(IEnumerable<Change> changes) =>
        Csv.Write(changes.Select(c => new[] { c.ElementId.ToString(), c.Parameter, c.Old, c.New }).Prepend(Header));

    public static List<Change> Read(string text)
    {
        var rows = Csv.Parse(text);
        if (rows.Count == 0 || !rows[0].SequenceEqual(Header))
            throw new FormatException("The change list must start with " + string.Join(",", Header));
        return rows.Skip(1).Select((r, i) =>
            r.Length == 4 && long.TryParse(r[0], out var id) && Parameters.Contains(r[1])
                ? new Change(id, r[1], r[2], r[3])
                : throw new FormatException($"Change list line {i + 2} is not ElementId, a known parameter, old value, new value"))
            .ToList();
    }
}
