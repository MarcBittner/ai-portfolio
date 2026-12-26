using System.Globalization;
using System.Text;

namespace HandoffCall;

/// <summary>The page both teams sign: what is proved, what must still be run and by when, and what is handed over as a risk.</summary>
public static class HandoffRecord
{
    public static string Write(Workspace w, Capability c)
    {
        var v = Decision.Make(w).Capabilities.Single(x => x.Id == c.Id);
        var t = new StringBuilder();
        void Line(string s = "") => t.Append(s).Append('\n');
        string N(double x) => x.ToString("0.#", CultureInfo.InvariantCulture);
        string Text(string id) => $"{id} {c.Criteria.First(k => k.Id == id).Text}";
        var head = c.Commits[^1];

        Line($"# Handoff record: {c.Name}");
        Line();
        Line($"Build {head.Id} of {Decision.LongDate(head.On)}. Opening on {Decision.LongDate(w.Opening)}. Written on {Decision.LongDate(w.Today)}.");
        Line(v.Call == Call.Take ? "Advice: hand over at this opening." : $"Advice: not at this opening. {Capital(v.Reason)}");
        Line($"Demand: ${c.Demand.Yearly.ToString("N0", CultureInfo.InvariantCulture)} a year hoped for, counted at {Decision.Chance(c.Demand.Basis) * 100:0}%. {c.Demand.Source}.");
        Line();
        Line("## Proved on this build");
        Line();
        var proved = v.Criteria.Where(k => k.State == CellState.Holds).ToList();
        if (proved.Count == 0) Line("Nothing yet.");
        foreach (var k in proved)
            Line($"- {Text(k.Id)}: {string.Join("; ", k.Cells.Select(x => c.Runs.First(r => r.Id == x.RunId)).Distinct().Select(r => $"\"{r.Name}\" on build {r.Commit}, {Evidence.Date(r.On)}{(r.Result == "" ? "" : ", " + r.Result)}"))}");
        Line();
        Line("## To do before the opening");
        Line();
        if (v.Plan is null) foreach (var b in v.Blocked) Line($"- Blocked. {b}");
        else
        {
            if (v.Plan.Fixes.Count + v.Plan.Checks.Count == 0) Line("Nothing.");
            void Do(Check q, string when) =>
                Line($"- [ ] {(q.Kind == "review" ? "Read" : "Run")}: {q.Name} ({N(q.Hours)} h{(q.LabDays > 0 ? $", {q.LabDays} {(q.LabDays == 1 ? "day" : "days")} in {w.Labs.First(l => l.Id == q.Lab).Name}" : "")}) for {string.Join(", ", q.Criteria)}{when}");
            foreach (var q in c.Checks.Where(q => v.Plan.StartNow.Contains(q.Id))) Do(q, ", can start now");
            foreach (var f in c.Fixes.Where(f => v.Plan.Fixes.Contains(f.Id))) Line($"- [ ] Fix: {f.Name} ({N(f.Hours)} h)");
            if (v.LastMerge is { } last && v.Plan.Checks.Count > 0) Line($"- [ ] Freeze the build: last merge on {Decision.LongDate(last)}");
            foreach (var q in c.Checks.Where(q => v.Plan.Checks.Contains(q.Id) && !v.Plan.StartNow.Contains(q.Id))) Do(q, "");
        }
        Line();
        Line("## Handed over as a named risk");
        Line();
        if (v.Plan is null || v.Plan.Carried.Count == 0) Line("None.");
        else foreach (var id in v.Plan.Carried)
        {
            var k = v.Criteria.First(x => x.Id == id);
            var why = k.State == CellState.Holds ? "Proved today, but a planned fix changes its files." : k.Cells.MaxBy(x => x.State)!.Reason;
            Line($"- {Text(id)}. {why} R&D owes {N(c.Criteria.First(x => x.Id == id).SupportHours)} h of help after the handoff. Owner: ____");
        }
        Line();
        Line("## Core may refuse when");
        Line();
        Line("- a run in the list above fails, or is missing on the day");
        Line("- a file that a proof depends on changes after its run:");
        foreach (var k in c.Criteria.Where(k => v.Plan is null || !v.Plan.Carried.Contains(k.Id))) Line($"  - {k.Id}: {string.Join(", ", k.Watches)}");
        Line();
        Line("Signed for R&D: ____    Signed for Core: ____");
        return t.ToString();
    }

    static string Capital(string s) => s.Length == 0 ? s : char.ToUpperInvariant(s[0]) + s[1..];
}
