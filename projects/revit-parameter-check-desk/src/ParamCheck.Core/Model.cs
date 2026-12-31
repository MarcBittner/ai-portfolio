namespace ParamCheck;

public class Model
{
    public const int MaxElements = 5000;
    public string[] Header { get; }
    public List<string[]> Rows { get; }
    private readonly Dictionary<long, string[]> byId = [];

    private Model(string[] header, List<string[]> rows) => (Header, Rows) = (header, rows);

    public static Model Read(string csv)
    {
        var all = Csv.Parse(csv.TrimStart('\uFEFF'));
        if (all.Count < 2) throw new FormatException("The export needs a header line and at least one element");
        if (all.Count - 1 > MaxElements) throw new FormatException($"The export has more than {MaxElements} elements");
        var header = all[0].Select(h => h.Trim()).ToArray();
        foreach (var needed in new[] { "ElementId", "Category" })
            if (!header.Contains(needed)) throw new FormatException($"The export has no {needed} column");
        var model = new Model(header, []);
        foreach (var (raw, line) in all.Skip(1).Select((r, i) => (r, i + 2)))
        {
            var row = header.Select((_, i) => i < raw.Length ? raw[i] : "").ToArray();
            if (!long.TryParse(model.Get(row, "ElementId"), out var id))
                throw new FormatException($"Line {line}: ElementId is not a number");
            if (!model.byId.TryAdd(id, row)) throw new FormatException($"Line {line}: ElementId {id} appears twice");
            model.Rows.Add(row);
        }
        return model;
    }

    public bool Has(string column) => Header.Contains(column);
    public string Get(string[] row, string column) => Array.IndexOf(Header, column) is var i and >= 0 ? row[i] : "";
    public string[]? Find(long id) => byId.GetValueOrDefault(id);
    public long Id(string[] row) => long.Parse(Get(row, "ElementId"));
    public string Write() => Csv.Write(Rows.Prepend(Header));

    public record Outcome(Change Change, string Result);

    public List<Outcome> Apply(IEnumerable<Change> changes) => changes.Select(change =>
    {
        if (Find(change.ElementId) is not { } row || !Has(change.Parameter)) return new Outcome(change, "not found");
        var i = Array.IndexOf(Header, change.Parameter);
        var decision = Changes.Decide(row[i], change);
        if (decision == Decision.Apply) row[i] = change.New;
        return new Outcome(change, decision switch { Decision.Apply => "applied", Decision.AlreadyDone => "already set", _ => "skipped: value changed" });
    }).ToList();
}
