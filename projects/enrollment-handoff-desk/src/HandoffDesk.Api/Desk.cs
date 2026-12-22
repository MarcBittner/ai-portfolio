using System.Text;

namespace HandoffDesk.Api;

public sealed record ReplayResult(int Recovered, int StillBlocked, int NewRecords, int AlreadyInPlace, string Message);

public sealed class Desk(IStore store)
{
    readonly SemaphoreSlim gate = new(1, 1);

    public async Task<ReplayResult> Replay(IReadOnlyList<string> studentIds)
    {
        await gate.WaitAsync();
        try
        {
            int recovered = 0, stillBlocked = 0, created = 0, skipped = 0;
            foreach (var id in studentIds)
            {
                var state = await store.Load();
                var failure = state.Failures.FirstOrDefault(f => f.StudentId == id);
                var cause = failure is null ? null : Catalog.Causes.First(c => c.Code == failure.Cause);
                if (cause is { Fix: not null } && !state.Fixes.Contains(cause.Code))
                {
                    await store.RecordAttempt(id, $"Replay: {Catalog.Steps[cause.Step - 1]}: {cause.Error}");
                    stillBlocked++;
                    continue;
                }
                for (var step = 1; step <= Catalog.Steps.Length; step++)
                {
                    if (await store.CompleteStep(id, step, $"Replay: {Catalog.Steps[step - 1]}: 201 created")) created++;
                    else skipped++;
                }
                if (failure is not null)
                {
                    await store.ClearFailure(id);
                    recovered++;
                }
                else await store.Append(id, "Replay: all four steps already in place, nothing written");
            }
            var message = stillBlocked > 0
                ? $"{stillBlocked} still blocked: apply the fix first, then replay."
                : $"{recovered} recovered. {created} records written, {skipped} already in place and skipped.";
            return new ReplayResult(recovered, stillBlocked, created, skipped, message);
        }
        finally
        {
            gate.Release();
        }
    }

    public static object Board(State s)
    {
        var failed = s.Failures.ToDictionary(f => f.StudentId);
        return new
        {
            term = Catalog.Term,
            daysToStart = Catalog.DaysToStart,
            admitted = s.Students.Count,
            ready = s.Students.Count - failed.Count,
            blocked = failed.Count,
            steps = Catalog.Steps,
            students = s.Students.Select(x => new
            {
                x.Id,
                x.Name,
                x.Program,
                done = Enumerable.Range(1, Catalog.Steps.Length).Count(step => s.Done.Contains((x.Id, step))),
                cause = failed.GetValueOrDefault(x.Id)?.Cause,
                attempts = failed.GetValueOrDefault(x.Id)?.Attempts ?? 0,
            }).OrderBy(x => x.cause is null).ThenBy(x => x.Id),
            causes = Catalog.Causes.Select(c => new
            {
                c.Code,
                c.Title,
                c.Why,
                c.Fix,
                c.Error,
                step = Catalog.Steps[c.Step - 1],
                fixApplied = s.Fixes.Contains(c.Code),
                blocked = s.Failures.Count(f => f.Cause == c.Code),
            }),
            options = Catalog.Options,
            decision = s.Decision,
        };
    }

    public static string Review(State s)
    {
        var (_, _, seeded) = Catalog.Seed();
        var sb = new StringBuilder();
        sb.AppendLine($"Post-incident review: enrollment handoffs before {Catalog.Term}");
        sb.AppendLine();
        sb.AppendLine($"Impact: {seeded.Count} admitted students could not enter class, {Catalog.DaysToStart} days before term start.");
        sb.AppendLine($"Now: {s.Failures.Count} still blocked.");
        sb.AppendLine();
        sb.AppendLine("Causes");
        foreach (var c in Catalog.Causes)
        {
            var total = seeded.Count(f => f.Cause == c.Code);
            var open = s.Failures.Count(f => f.Cause == c.Code);
            var status = open == 0 ? "recovered" : $"{open} still blocked";
            sb.AppendLine($"- {c.Title}: {total} {(total == 1 ? "student" : "students")}, {status}. {c.Why}");
        }
        sb.AppendLine();
        var chosen = Catalog.Options.FirstOrDefault(o => o.Code == s.Decision?.Option);
        sb.AppendLine("Decision");
        if (chosen is null) sb.AppendLine("Not yet recorded.");
        else
        {
            sb.AppendLine($"{chosen.Title} ({chosen.Effort}). Why: {s.Decision!.Reason}");
            sb.AppendLine($"Accepted risk: {chosen.Risk}");
        }
        return sb.ToString();
    }
}
