namespace ColumnProof;

using Row = Dictionary<string, string>;

public sealed record Table(IReadOnlyList<string> Columns, IReadOnlyList<Row> Rows);
public sealed record Mapping(string Column, string Field, string Type);
public sealed record PartnerConfig(string Partner, string Key, string StatusColumn, string CorrectedStatus, IReadOnlyList<Mapping> Mappings);

public static class Comparison
{
    public static FileCheck Check(PartnerConfig config, Table records, Table file) => throw new NotImplementedException();
}

public enum Outcome { Kept, Moved, CannotSettle, Contradicted, Ambiguous }
public sealed record Candidate(string Column, int Same, int Repeated, int SameTelling, int Telling);
public sealed record FieldCheck(string Field, string Column, bool Present, Outcome Outcome, string? Chosen, int Telling, IReadOnlyList<Candidate> Candidates);
public sealed record FileCheck(bool Held, int Repeated, int Corrected, IReadOnlyList<FieldCheck> Fields);
