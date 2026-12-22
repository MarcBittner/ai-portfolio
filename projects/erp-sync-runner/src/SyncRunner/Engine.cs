namespace SyncRunner;

public delegate Task Delay(TimeSpan wait);

public class Engine(Store store, IReadOnlyList<Pipeline> pipelines, Delay delay)
{
    public async Task<int> Run(string pipelineId, string actor)
    {
        var p = Find(pipelineId);
        var run = await store.StartRun(p.Id);
        var steps = new List<Step>();
        var outcomes = new Dictionary<string, Outcome>();
        IReadOnlyList<Row> rows = [];
        var extractCalls = 0;
        var loads = 0;

        var ok = await RunStep(p, steps, "extract", () =>
        {
            if (++extractCalls <= p.SimulatedFaults.ExtractFailures)
                throw new ErpUnavailable("The ERP answered 503 Service Unavailable.");
            rows = Feeds.For(p.Id);
            return Task.FromResult($"Read {rows.Count} records.");
        });

        ok = ok && await RunStep(p, steps, "validate", async () =>
        {
            var bad = 0;
            foreach (var row in rows)
                if ((await store.Preview(p, row)).Outcome is Outcome.Rejected or Outcome.Held) bad++;
            return $"{rows.Count - bad} ready, {bad} held or rejected.";
        });

        ok = ok && await RunStep(p, steps, "load", async () =>
        {
            var drop = ++loads == 1 ? p.SimulatedFaults.DropAfterRecords : int.MaxValue;
            var skipped = 0;
            var done = 0;
            foreach (var row in rows)
            {
                if (done == drop)
                    throw new ErpUnavailable($"Connection dropped after {done} records.");
                var decision = await store.Apply(p, row, run, approved: false);
                // A record written by an earlier attempt of this run keeps its first outcome.
                if (!outcomes.TryAdd(Rules.Key(p.Id, row), decision.Outcome)) skipped++;
                done++;
            }
            return skipped > 0
                ? $"Finished. {skipped} records handled before the drop were not written twice."
                : "Finished.";
        });

        await store.FinishRun(run, ok ? "succeeded" : "failed", steps, outcomes.Values);
        await store.Audit(actor, $"Run {run}: {p.Name} {(ok ? "succeeded" : "failed")}.");
        return run;
    }

    private async Task<bool> RunStep(Pipeline p, List<Step> steps, string name, Func<Task<string>> work)
    {
        var step = new Step(name, []);
        steps.Add(step);
        var waited = 0;
        for (var n = 1; n <= p.Retry.MaxAttempts; n++)
        {
            try
            {
                step.Attempts.Add(new(n, true, await work(), waited));
                return true;
            }
            catch (ErpUnavailable error)
            {
                step.Attempts.Add(new(n, false, error.Message, waited));
                if (n == p.Retry.MaxAttempts) break;
                waited = p.Retry.BackoffMs[Math.Min(n - 1, p.Retry.BackoffMs.Length - 1)];
                await delay(TimeSpan.FromMilliseconds(waited));
            }
        }
        return false;
    }

    public Pipeline Find(string id) =>
        pipelines.FirstOrDefault(p => p.Id == id) ?? throw new Refused($"No pipeline called {id}.");
}
