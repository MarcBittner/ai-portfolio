namespace ColumnProof;

using Row = Dictionary<string, string>;

public enum Outcome { Kept, Moved, CannotSettle, Contradicted, Ambiguous }

/// <param name="Same">Agreeing rows among all repeated ones, corrected ones included: for showing.</param>
/// <param name="SameTelling">Agreeing rows among those that can tell: the only count the rule uses.</param>
public sealed record Candidate(string Column, int Same, int Repeated, int SameTelling, int Telling);

public sealed record FieldCheck(string Field, string Column, bool Present, Outcome Outcome, string? Chosen, int Telling, IReadOnlyList<Candidate> Candidates);

/// <summary>A row the partner sent before: what we hold, and what came today.</summary>
public sealed record Repeat(Row Held, Row Sent, bool Corrected);

public sealed record FileCheck(bool Held, int Repeated, int Corrected, IReadOnlyList<FieldCheck> Fields)
{
    /// <summary>Which column each field would be read from; null while any field is unsettled.</summary>
    public IReadOnlyDictionary<string, string>? Proposal =>
        Fields.All(f => f.Chosen is not null) ? Fields.ToDictionary(f => f.Field, f => f.Chosen!) : null;
}

/// <summary>
/// Holds every loaded column of a file against the rows the partner has sent before.
/// The two limits are this demo's own choice.
/// </summary>
public static class Comparison
{
    public const int LeastTelling = 20;
    public const int LeastPercent = 95;

    public static List<Repeat> Repeats(PartnerConfig config, Table records, Table file)
    {
        if (!file.Columns.Contains(config.Key)) return [];
        var held = records.Rows.ToDictionary(r => r[config.KeyMapping.Field]);
        var status = file.Columns.Contains(config.StatusColumn);
        return file.Rows.Where(r => held.ContainsKey(r[config.Key]))
            .Select(r => new Repeat(held[r[config.Key]], r, status && r[config.StatusColumn] == config.CorrectedStatus))
            .ToList();
    }

    public static FileCheck Check(PartnerConfig config, Table records, Table file)
    {
        var repeats = Repeats(config, records, file);
        var types = file.Columns.ToDictionary(c => c, c => file.TypeOf(c, config.DateFormat));
        bool Fits(string column, Mapping m) => types.ContainsKey(column) && Table.Fits(types[column], m.Type);

        var checks = new Dictionary<string, FieldCheck>();
        var claimed = new HashSet<string> { config.Key, config.StatusColumn };

        // First the fields whose own column still agrees with us.
        foreach (var m in config.Compared.Where(m => Fits(m.Column, m)))
        {
            var check = Judge(m, [m.Column], repeats);
            checks[m.Field] = check;
            if (check.Outcome == Outcome.Kept) claimed.Add(m.Column);
        }

        // Then, for the rest, every column that no other field has claimed.
        foreach (var m in config.Compared.Where(m => checks.GetValueOrDefault(m.Field)?.Chosen is null))
        {
            var candidates = file.Columns.Where(c => !claimed.Contains(c) && Fits(c, m)).ToList();
            checks[m.Field] = Judge(m, candidates, repeats);
        }

        // One column cannot be two fields.
        foreach (var shared in checks.Values.Where(c => c.Chosen is not null).GroupBy(c => c.Chosen).Where(g => g.Count() > 1).SelectMany(g => g).ToList())
            checks[shared.Field] = shared with { Outcome = Outcome.Ambiguous, Chosen = null };

        var fields = config.Compared.Select(m => checks[m.Field]).ToList();
        var held = !file.Columns.Contains(config.Key) || fields.Any(f => f.Outcome != Outcome.Kept);
        return new FileCheck(held, repeats.Count, repeats.Count(r => r.Corrected), fields);
    }

    static FieldCheck Judge(Mapping m, IReadOnlyList<string> columns, List<Repeat> repeats)
    {
        bool Agrees(Repeat r, string column) => Table.Same(r.Held[m.Field], r.Sent[column], m.Type);

        // A corrected row may rightly differ, so it proves nothing about a column. Where there are
        // several candidates, neither does a row in which they all hold the same value.
        var telling = repeats.Where(r => !r.Corrected)
            .Where(r => columns.Count < 2 || columns.Any(c => !Table.Same(r.Sent[columns[0]], r.Sent[c], m.Type)))
            .ToList();
        var candidates = columns.Select(c => new Candidate(c, repeats.Count(r => Agrees(r, c)), repeats.Count,
            telling.Count(r => Agrees(r, c)), telling.Count)).ToList();
        var passing = candidates.Where(c => c.Telling >= LeastTelling && c.SameTelling * 100 >= LeastPercent * c.Telling).ToList();

        var present = columns.Contains(m.Column);
        var (outcome, chosen) = passing switch
        {
            [var only] => (only.Column == m.Column ? Outcome.Kept : Outcome.Moved, only.Column),
            [_, _, ..] => (Outcome.Ambiguous, null),
            _ => (telling.Count < LeastTelling ? Outcome.CannotSettle : Outcome.Contradicted, (string?)null),
        };
        return new FieldCheck(m.Field, m.Column, present, outcome, chosen, telling.Count, candidates);
    }
}
