using System.Diagnostics;

namespace Packager;

public record EvalRow(string Name, int Passed, int Handed, int Broken, double SandboxRuns, double Ms);
public record EvalReport(int Cases, List<EvalRow> Rows);

public static class Evaluation
{
    public static async Task<EvalReport> Run()
    {
        var cases = Data.EvalCases().ToList();
        return new(cases.Count, [await Copy(cases), await Agentic(cases, "Agent, memory off", memory: false), await Agentic(cases, "Agent, memory on", memory: true)]);
    }

    /// <summary>The shortcut: copy the closest packaged app and publish without testing.</summary>
    private static async Task<EvalRow> Copy(List<Release> cases)
    {
        using var store = new Store();
        var passed = 0;
        var clock = Stopwatch.StartNew();
        foreach (var r in cases)
        {
            var run = new Run(r);
            var tools = new PackagingPlugin(store, run);
            tools.ReadNote();
            run.Recalled = true;
            tools.SearchCatalog();
            tools.DraftPackage();
            if (Sandbox.Run(r, run.Package!).Passed) passed++;
        }
        await Task.CompletedTask;
        return new("Copy the closest app, no test", passed, 0, cases.Count - passed, 0, Math.Round(clock.Elapsed.TotalMilliseconds / cases.Count, 2));
    }

    private static async Task<EvalRow> Agentic(List<Release> cases, string name, bool memory)
    {
        using var shared = new Store();
        int passed = 0, handed = 0, tests = 0;
        var clock = new Stopwatch();
        foreach (var r in cases)
        {
            using var fresh = memory ? null : new Store();
            clock.Start();
            var run = await new Agent(fresh ?? shared).Package(r, new RulePlanner());
            clock.Stop();
            tests += run.Attempts;
            if (run.Status == "awaiting_approval") passed++; else handed++;
        }
        return new(name, passed, handed, 0, Math.Round((double)tests / cases.Count, 2), Math.Round(clock.Elapsed.TotalMilliseconds / cases.Count, 2));
    }
}
