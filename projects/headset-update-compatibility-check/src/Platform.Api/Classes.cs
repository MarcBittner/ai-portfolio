using System.Collections.Concurrent;
using System.Security.Cryptography;
using Platform.Api.Data;

namespace Platform.Api;

public sealed record LearnerRow(
    string Learner, int Headset, string App, bool Online, int Score, int Max, int Counted, int Steps,
    int Late, int Waiting, List<string> Missing);

public sealed record Counters(int Sent, int Stored, int Repeats, int Refused);

public sealed record ClassView(
    string ClassId, string RunsOn, string Stage, bool Closed, int? Dropped, string LastEvent,
    Counters Counters, List<LearnerRow> Learners, List<string> Refusals, Dictionary<string, string> Blocked);

/// <summary>The visitor's class: its headsets and how far it has got.</summary>
public sealed class ClassRun
{
    public required string Id { get; init; }
    public required string RunsOn { get; init; }
    public required List<Headset> Headsets { get; init; }
    public required HttpClient Http { get; init; }
    public string Stage { get; set; } = "new";
    public bool Closed { get; set; }
    public int? Dropped { get; set; }
    public string LastEvent { get; set; } = "The class is ready to start.";
    public DateTimeOffset Used { get; set; } = DateTimeOffset.UtcNow;
    public SemaphoreSlim Lock { get; } = new(1);
}

public sealed class Classes(ResultStore store, Tokens tokens)
{
    private const int Most = 100;
    private static readonly TimeSpan Idle = TimeSpan.FromMinutes(30);
    private readonly ConcurrentDictionary<string, ClassRun> _runs = new();

    public ClassRun? Find(string id) => _runs.GetValueOrDefault(id);

    public async Task<ClassRun> CreateAsync(string address, string runsOn)
    {
        var old = _runs.Values.OrderByDescending(r => r.Used)
            .Where((r, i) => i >= Most - 1 || DateTimeOffset.UtcNow - r.Used > Idle).ToList();
        foreach (var run in old)
        {
            if (!_runs.TryRemove(run.Id, out _)) continue;
            await store.DeleteSessionAsync(run.Id);
            run.Http.Dispose();
        }
        var id = "class-" + Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(6));
        await store.CreateSessionAsync(id);
        var http = new HttpClient { BaseAddress = new Uri(address), Timeout = TimeSpan.FromSeconds(20) };
        var headsets = Scenario.Class.Select(c => new Headset(c.Headset, c.App, id, tokens.Headset(id, c.Headset), http)).ToList();
        return _runs[id] = new ClassRun { Id = id, RunsOn = runsOn, Headsets = headsets, Http = http };
    }

    /// <summary>Why an action cannot be done now, or null when it can.</summary>
    public static string? Blocked(ClassRun run, string action) => action switch
    {
        "start" => run.Stage == "new" ? null : "The class has already started.",
        "drop" => run.Stage switch { "new" => "Start the class first.", "started" => null, _ => "One connection has already been dropped." },
        "reconnect" => run.Stage switch { "dropped" => null, "new" or "started" => "Drop a connection first.", _ => "The headset is already back." },
        "close" => run.Stage == "new" ? "Start the class first." : run.Closed ? "The class is already closed." : null,
        "changed-score" => run.Stage is "back" ? null : "Bring a dropped headset back first.",
        _ => "There is no such action.",
    };

    public async Task ActAsync(ClassRun run, string action, int headsetNumber)
    {
        // The patient was treated a few minutes ago; whole seconds, as a headset clock reports them.
        var at = DateTimeOffset.FromUnixTimeSeconds(DateTimeOffset.UtcNow.ToUnixTimeSeconds()).AddSeconds(-60);
        async Task<List<Exchange>> Play(int from, int to)
        {
            var sent = new List<Exchange>();
            foreach (var h in run.Headsets)
            {
                for (var step = from; step <= to; step++) h.Record(step, at.AddSeconds(step));
                sent.AddRange(await h.FlushAsync());
            }
            return sent;
        }

        switch (action)
        {
            case "start":
                var first = await Play(1, 4);
                run.Stage = "started";
                run.LastEvent = $"Six headsets sent steps 1 to 4: {first.Count(x => x.Status == 200)} of {first.Count} accepted.";
                break;
            case "drop":
                run.Headsets[headsetNumber - 1].Online = false;
                run.Dropped = headsetNumber;
                var rest = await Play(5, 8);
                run.Stage = "dropped";
                run.LastEvent = $"Headset {headsetNumber} lost its connection. The class went on: {rest.Count} results arrived, and headset {headsetNumber} is holding 4.";
                break;
            case "reconnect":
                var back = run.Headsets[run.Dropped!.Value - 1];
                back.Online = true;
                var held = back.Queue.Count;
                await back.FlushAsync(answersLost: true);
                var again = await back.FlushAsync();
                run.Stage = "back";
                run.LastEvent = $"Headset {back.Number} sent its {held} waiting results, never heard the answers, and sent all {again.Count} again. Each is counted once.";
                break;
            case "close":
                await store.CloseSessionAsync(run.Id);
                run.Closed = true;
                run.LastEvent = "The instructor closed the class. Results that arrive now are kept and marked late.";
                break;
            case "changed-score":
                var headset = run.Headsets[run.Dropped!.Value - 1];
                var original = headset.FirstSent!;
                var score = original.Performance.Score == 0 ? Scenario.PointsPerStep : 0;
                var changed = await headset.SendAsync(original with { Performance = original.Performance with { Score = score } });
                run.LastEvent = $"Headset {headset.Number} sent step {original.StepId} again with score {score}. Answer: {changed.Status}" +
                    (changed.Status == 409 ? " Conflict. The stored score stays." : ".");
                break;
        }
    }

    public async Task<ClassView> ViewAsync(ClassRun run)
    {
        var results = await store.ResultsAsync(run.Id);
        var deliveries = await store.DeliveriesAsync(run.Id);
        var learners = Scenario.Class.Select(c =>
        {
            var mine = results.Where(r => r.Headset == c.Headset).ToList();
            var headset = run.Headsets[c.Headset - 1];
            var missing = Scenario.Steps.Where(s => mine.All(r => r.StepId != s.Id)).Select(s => s.Name).ToList();
            return new LearnerRow(c.Learner, c.Headset, c.App, headset.Online, mine.Sum(r => r.Score),
                Scenario.Steps.Length * Scenario.PointsPerStep, mine.Count, Scenario.Steps.Length,
                mine.Count(r => r.Late), headset.Queue.Count, missing);
        }).ToList();
        var counters = new Counters(deliveries.Count, results.Count, deliveries.Count(d => d.Note == "repeat"), deliveries.Count(d => d.Status != 200));
        var refusals = deliveries.Where(d => d.Status != 200)
            .Select(d => $"Headset {d.Headset}, {d.Status}{(d.Status == 409 ? " Conflict" : "")}: {d.Note}").Distinct().ToList();
        var blocked = new[] { "start", "drop", "reconnect", "close", "changed-score" }
            .Select(a => (a, why: Blocked(run, a))).Where(x => x.why is not null).ToDictionary(x => x.a, x => x.why!);
        return new(run.Id, run.RunsOn, run.Stage, run.Closed, run.Dropped, run.LastEvent, counters, learners, refusals, blocked);
    }
}
