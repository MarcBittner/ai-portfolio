namespace HandoffDesk.Api;

public interface IStore
{
    Task Reset();
    Task<State> Load();
    Task<IReadOnlyList<string>> Log(string studentId);
    /// <summary>Returns false, and writes nothing, when the step was already complete.</summary>
    Task<bool> CompleteStep(string studentId, int step, string line);
    Task RecordAttempt(string studentId, string line);
    Task ClearFailure(string studentId);
    Task ApplyFix(string cause);
    Task Append(string studentId, string line);
    Task Decide(Decision decision);
}

public sealed class MemoryStore : IStore
{
    const int LogCap = 60;
    readonly object gate = new();
    List<Student> students = [];
    HashSet<(string, int)> done = [];
    List<Failure> failures = [];
    HashSet<string> fixes = [];
    Dictionary<string, List<string>> log = [];
    Decision? decision;

    public MemoryStore() => Reset().GetAwaiter().GetResult();

    public Task Reset()
    {
        lock (gate)
        {
            var (s, d, f) = Catalog.Seed();
            students = s;
            done = [.. d];
            failures = f;
            fixes = [];
            decision = null;
            log = Catalog.SeedLog().GroupBy(x => x.Student).ToDictionary(g => g.Key, g => g.Select(x => x.Line).ToList());
        }
        return Task.CompletedTask;
    }

    public Task<State> Load()
    {
        lock (gate) return Task.FromResult(new State([.. students], new HashSet<(string, int)>(done), [.. failures], new HashSet<string>(fixes), decision));
    }

    public Task<IReadOnlyList<string>> Log(string studentId)
    {
        lock (gate) return Task.FromResult<IReadOnlyList<string>>(log.TryGetValue(studentId, out var l) ? [.. l] : []);
    }

    public async Task<bool> CompleteStep(string studentId, int step, string line)
    {
        lock (gate) if (!done.Add((studentId, step))) return false;
        await Append(studentId, line);
        return true;
    }

    public Task RecordAttempt(string studentId, string line)
    {
        lock (gate) failures = failures.Select(f => f.StudentId == studentId ? f with { Attempts = f.Attempts + 1 } : f).ToList();
        return Append(studentId, line);
    }

    public Task ClearFailure(string studentId)
    {
        lock (gate) failures.RemoveAll(f => f.StudentId == studentId);
        return Task.CompletedTask;
    }

    public Task ApplyFix(string cause)
    {
        lock (gate) fixes.Add(cause);
        return Task.CompletedTask;
    }

    public Task Append(string studentId, string line)
    {
        lock (gate)
        {
            if (!log.TryGetValue(studentId, out var l)) log[studentId] = l = [];
            l.Add(line);
            if (l.Count > LogCap) l.RemoveAt(0);
        }
        return Task.CompletedTask;
    }

    public Task Decide(Decision d)
    {
        lock (gate) decision = d;
        return Task.CompletedTask;
    }
}
