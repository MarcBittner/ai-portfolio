namespace SliceCutover.Domain;

public sealed record Check(string Id, string Label, bool Pass, string Detail);

public sealed record GateResult(string Direction, bool Open, IReadOnlyList<Check> Checks);

public static class Gate
{
    public const int Compared = 40, PerKind = 3;

    public static GateResult ToNew(Evidence evidence, IReadOnlyList<RowFinding> rows, bool relayUp)
    {
        var open = evidence.Differences.Where(d => !d.Accepted).ToList();
        var thin = evidence.Kinds.Where(k => k.Count < PerKind).ToList();
        var apart = rows.Where(r => r.State != RowState.InStep).ToList();
        return Result("to-new",
        [
            new("answers", "Both systems give the same answer", open.Count == 0, open.Count == 0
                ? evidence.Differences.Count == 0 ? $"All {evidence.Compared} compared requests match" : $"The remaining differences are accepted under {evidence.AcceptedUnder}"
                : string.Join(". ", open.Select(d => $"{d.Count} of {evidence.Compared} requests differ: {d.Title}"))),
            new("traffic", $"At least {Compared} requests compared", evidence.Compared >= Compared, $"{evidence.Compared} compared under the current rule"),
            new("kinds", $"Every kind of request seen {PerKind} times", thin.Count == 0, thin.Count == 0
                ? "Including withdrawals and corrections"
                : "Too few to trust: " + string.Join(", ", thin.Select(k => $"{k.Kind} ({k.Count})")) + ". Enough traffic is not the right traffic"),
            new("copy", "The new database is in step with DB2", apart.Count == 0, apart.Count == 0 ? $"{rows.Count} rows, same version and values" : Rows(apart)),
            Relay(relayUp),
        ]);
    }

    public static GateResult ToOld(IReadOnlyList<RowFinding> rows, bool relayUp)
    {
        Check Rule(string id, string label, RowState state, string good)
        {
            var hit = rows.Where(r => r.State == state).ToList();
            return new(id, label, hit.Count == 0, hit.Count == 0 ? good : Rows(hit));
        }
        var held = rows.Count(r => r.State is RowState.DoesNotFit or RowState.ChangedBehind);
        return Result("to-old",
        [
            Rule("arrived", "No write is still on its way to DB2", RowState.NotArrived, held == 0 ? $"All {rows.Count} rows have arrived" : $"{held} {(held == 1 ? "row is" : "rows are")} held up by another check"),
            Rule("fit", "The old table can hold every value", RowState.DoesNotFit, "No value is wider than its old column"),
            Rule("behind", "Nobody changed DB2 behind the facade", RowState.ChangedBehind, "Every old row is as the relay wrote it"),
            Relay(relayUp),
        ]);
    }

    static Check Relay(bool up) => new("relay", "Relay is up", up, up ? "Changes are delivered as they are saved" : "The relay has stopped. Saved changes wait in the outbox");

    static GateResult Result(string direction, IReadOnlyList<Check> checks) => new(direction, checks.All(c => c.Pass), checks);

    static string Rows(List<RowFinding> rows)
        => string.Join(". ", rows.Take(3).Select(r => $"{r.Key}: {r.Detail}")) + (rows.Count > 3 ? $". And {rows.Count - 3} more" : "");
}
