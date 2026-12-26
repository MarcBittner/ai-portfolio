using System.Security.Cryptography;
using System.Text.Json;

namespace EditReview;

/// <summary>Everything known about one change after it was split, compiled and run.</summary>
public sealed record Study(
    Change Change, IReadOnlyList<Edit> Edits, IReadOnlyList<Variant> Variants, Signature Before, Signature After,
    IReadOnlyList<Leaf> Leaves, IReadOnlyList<Pool> Pools, Review Review)
{
    public IReadOnlyList<Hunk> Hunks => Edits.SelectMany(e => e.Hunks).OrderBy(h => h.Id).ToList();

    /// <summary>The agent's code with whole edits taken out.</summary>
    public string Without(IEnumerable<int> edits)
    {
        var gone = Edits.Where(e => edits.Contains(e.Id)).SelectMany(e => e.Hunks).Select(h => h.Id).ToHashSet();
        return EditReview.Hunks.Apply(Change.Before!, Hunks, Hunks.Select(h => h.Id).Where(id => !gone.Contains(id)).ToHashSet());
    }
}

public sealed class Reviewer(Runner runner)
{
    public const int MaxCode = 20_000, MaxTicket = 4_000, MaxCases = 20_000, FewestCases = 1_000;
    const int Remember = 16;

    readonly SemaphoreSlim running = new(1), waiting = new(3);
    readonly LinkedList<(string Key, Study Study)> recent = [];

    public async Task<Review> ReviewAsync(Change change, CancellationToken stop = default) => (await StudyAsync(change, stop)).Review;

    public async Task<Study> StudyAsync(Change change, CancellationToken stop = default)
    {
        change = Tidy(change);
        var key = Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(change with { Ticket = "" })));
        if (Recall(key) is { } known) return known with { Change = change };
        return await Alone(async () =>
        {
            if (Recall(key) is { } justMade) return justMade with { Change = change };
            var study = await Make(change, stop);
            lock (recent)
            {
                recent.AddFirst((key, study));
                if (recent.Count > Remember) recent.RemoveLast();
            }
            return study;
        }, stop);
    }

    Study? Recall(string key)
    {
        lock (recent)
        {
            var node = recent.First;
            while (node is not null && node.Value.Key != key) node = node.Next;
            if (node is null) return null;
            recent.Remove(node);
            recent.AddFirst(node);
            return node.Value.Study;
        }
    }

    /// <summary>One run at a time, with a short queue: the machine is small.</summary>
    public async Task<T> Alone<T>(Func<Task<T>> work, CancellationToken stop)
    {
        if (!waiting.Wait(0, stop)) throw new BusyException();
        try
        {
            await running.WaitAsync(stop);
            try { return await work(); }
            finally { running.Release(); }
        }
        finally { waiting.Release(); }
    }

    static Change Tidy(Change c)
    {
        string Need(string? code, string name) =>
            string.IsNullOrWhiteSpace(code) ? throw new InputException($"Paste the {name}.")
            : code.Length > MaxCode ? throw new InputException($"The {name} is longer than {MaxCode:N0} characters. Paste only the rule and its types.") : Hunks.Normal(code);
        if (c.Ticket?.Length > MaxTicket) throw new InputException($"The ticket is longer than {MaxTicket:N0} characters.");
        return new((c.Ticket ?? "").Trim(), Need(c.Before, "old code"), Need(c.After, "agent's code"),
            string.IsNullOrWhiteSpace(c.Tests) ? null : Need(c.Tests, "tests"), string.IsNullOrWhiteSpace(c.Method) ? null : c.Method.Trim());
    }

    async Task<Study> Make(Change change, CancellationToken stop)
    {
        using var limit = CancellationTokenSource.CreateLinkedTokenSource(stop);
        limit.CancelAfter(TimeSpan.FromSeconds(20));
        try { return await Make(change, limit.Token, stop); }
        catch (OperationCanceledException) when (!stop.IsCancellationRequested) { throw new InputException("This code takes too long to compile."); }
    }

    async Task<Study> Make(Change change, CancellationToken compile, CancellationToken stop)
    {
        var before = Compiler.Checked(change.Before!, "old code", compile);
        var after = Compiler.Checked(change.After!, "agent's code", compile);
        var (oldMethod, newMethod) = Shape.Pick(before, after, change.Method);
        var (oldSign, newSign) = (Shape.Read(oldMethod), Shape.Read(newMethod));
        if (newSign.Returns.Kind == "string")
        {
            var words = new[] { before, after }.SelectMany(c => c.Code.GetRoot(compile).DescendantTokens())
                .Where(t => t.Value is string).Select(t => (string)t.Value!).Distinct().Take(200).ToList();
            (oldSign, newSign) = (oldSign with { Returns = oldSign.Returns with { Names = words } }, newSign with { Returns = newSign.Returns with { Names = words } });
        }
        if (oldSign.Returns.Kind != newSign.Returns.Kind)
            throw new InputException($"{newSign.Method} returned {oldSign.Returns.Cs} and now returns {newSign.Returns.Cs}, so the results cannot be compared.");

        Compiled? tests = null;
        string? testsProblem = null;
        if (change.Tests is not null)
        {
            tests = Compiler.Compile(change.After!, change.Tests, compile);
            CheckTests(tests, "tests");
            if (tests.Error is not null) testsProblem = $"The tests do not compile with the agent's code. {char.ToUpper(tests.Error[0])}{tests.Error[1..]}";
        }

        var leaves = Shape.Leaves(oldSign, newSign);
        var pools = Shape.Pools(leaves, before, after, testsProblem is null ? tests : null);
        var hunks = Hunks.Diff(change.Before!, change.After!);
        var (edits, without) = Split(change.Before!, hunks, compile);

        var variants = new List<Variant> { new("before", before.Image!, oldSign), new("after", after.Image!, newSign) };
        foreach (var e in edits)
        {
            if (Trial(without[e.Id], change.Method ?? newSign.Method) is { } w) variants.Add(new($"without:{e.Id}", w.Image, w.Signature));
            var alone = Compiler.Compile(Hunks.Apply(change.Before!, hunks, e.Hunks.Select(h => h.Id).ToHashSet()), null, compile);
            if (Trial(alone, change.Method ?? newSign.Method) is { } a) variants.Add(new($"alone:{e.Id}", a.Image, a.Signature));
        }
        var images = new List<TestImage>();
        if (tests is { Error: null })
        {
            images.Add(new("agent:after", tests.Image!));
            foreach (var e in edits)
                if (Compiler.Compile(Hunks.Apply(change.Before!, hunks, hunks.Select(h => h.Id).Except(e.Hunks.Select(h => h.Id)).ToHashSet()), change.Tests, compile) is { Image: { } image })
                    images.Add(new($"agent:without:{e.Id}", image));
        }

        var job = new Job(variants, leaves, pools, edits.Count, MaxCases, images);
        var result = await RunTrials(job, stop);
        var review = View(result, edits, testsProblem);
        return new(change, edits, variants, oldSign, newSign, leaves, pools, review);
    }

    /// <summary>A trial version with one edit removed may hang although neither real version does. It is then left out.</summary>
    public async Task<JobResult> RunTrials(Job job, CancellationToken stop)
    {
        while (true)
        {
            var result = await runner.RunAsync(job, stop);
            if (result.Stuck is not { } s) return result;
            var trial = s.Variant.Contains("without:") || s.Variant.Contains("alone:") || s.Variant == "selective";
            if (!trial) return result with { Stuck = s with { Variant = Runner.Plain(s.Variant) } };
            job = job with { Variants = job.Variants.Where(v => v.Name != s.Variant).ToList(), Tests = job.Tests.Where(t => t.Name != s.Variant).ToList() };
        }
    }

    public static void CheckTests(Compiled c, string name) =>
        Compiler.Fence(() => Guard.Check(c.Compilation.GetSemanticModel(c.Tests!), c.Tests!.GetRoot(), true), name);

    static (string Image, Signature Signature)? Trial(Compiled c, string method)
    {
        if (c.Image is null) return null;
        try
        {
            var m = Shape.Methods(c).Where(m => m.Name == method).ToList();
            return m.Count == 1 ? (c.Image, Shape.Read(m[0])) : null;
        }
        catch (InputException) { return null; }
    }

    /// <summary>Hunks whose removal alone does not compile are joined until every group can be taken out on its own.</summary>
    static (List<Edit>, Dictionary<int, Compiled>) Split(string before, List<Hunk> hunks, CancellationToken stop)
    {
        var groups = hunks.Select(h => new HashSet<int> { h.Id }).ToList();
        var made = new Dictionary<string, Compiled>();
        Compiled Without(IEnumerable<int> gone)
        {
            var set = gone.ToHashSet();
            var key = string.Join(",", set.Order());
            if (!made.TryGetValue(key, out var c))
                made[key] = c = Compiler.Compile(Hunks.Apply(before, hunks, hunks.Select(h => h.Id).Where(id => !set.Contains(id)).ToHashSet()), null, stop);
            return c;
        }
        while (groups.FirstOrDefault(g => Without(g).Error is not null) is { } bad)
        {
            var partner = groups.Where(g => g != bad).FirstOrDefault(g => Without(g.Concat(bad)).Error is null);
            var broken = partner is not null ? [partner] : groups.Where(g => g != bad && Without(g).Error is not null).ToList();
            if (broken.Count == 0) broken = groups.Where(g => g != bad).ToList();
            foreach (var g in broken) { bad.UnionWith(g); groups.Remove(g); }
        }
        var edits = groups.OrderBy(g => g.Min()).Select((g, i) => new Edit(i + 1, hunks.Where(h => g.Contains(h.Id)).ToList())).ToList();
        return (edits, edits.ToDictionary(e => e.Id, e => Without(e.Hunks.Select(h => h.Id))));
    }

    static Review View(JobResult r, List<Edit> edits, string? testsProblem)
    {
        var agent = r.Tests.GetValueOrDefault("agent:after") ?? [];
        var views = edits.Select(e =>
        {
            var mine = r.Behaviours.Where(b => !b.Overlap && b.Lead == e.Id).ToList();
            var noticed = r.Tests.TryGetValue($"agent:without:{e.Id}", out var t)
                ? agent.Where(a => a.Passed && t.Any(x => x.Test == a.Test && !x.Passed)).Select(a => a.Test).ToList() : null;
            return new EditView(e.Id, e.Hunks, mine, noticed?.Count, noticed ?? []);
        }).ToList();
        return new(r.Cases, r.Partial, views, r.Behaviours.Where(b => !b.Overlap && b.Lead is null).ToList(),
            r.Behaviours.Where(b => b.Overlap).ToList(), agent, testsProblem, r.Stuck);
    }
}
