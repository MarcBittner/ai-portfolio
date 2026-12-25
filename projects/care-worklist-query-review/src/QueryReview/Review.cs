using System.Reflection;
using Microsoft.Data.Sqlite;
using QueryReview.Clinic;

namespace QueryReview;

/// <summary>A test the reviewer kept: this one subject, alone in a database, must be on the list or off it.</summary>
public record Kept(int Key, string Fact, bool Listed);

public record Ask(string Task, string? Today, string Code, List<Kept>? Kept, List<string>? Intended);

public record Side(int Rows, int Trips, int TripsOnHalf, int Fetched, List<Sent> Queries, List<string> SqlServer);

public record Changed(int Key, string Column, string Was, string Is);

public record KeptResult(int Key, string Fact, bool Listed, bool Passed, string Why);

public record Finding(string Level, string Text);

public record Verdict(string Word, string Headline, List<Finding> Findings, Side? Before, Side? After, List<Group> Groups,
    int Lost, int Added, int Different, int Unexplained, List<Changed> Examples, List<KeptResult> Tests, string Brief);

public sealed class Reviewer : IDisposable
{
    readonly List<Patient> _people = Seed.Patients();
    readonly SqliteConnection _all, _half;
    readonly SemaphoreSlim _one = new(1);
    readonly Dictionary<string, Dictionary<int, List<Fact>>> _facts;

    public Reviewer()
    {
        // Two copies of the people, because adding them to a database ties the objects to it.
        _all = Seed.Database(Seed.Patients());
        _half = Seed.Database(Seed.Patients().Take(Seed.People / 2));
        _facts = CareTasks.All.ToDictionary(t => t.Id, t => _people.SelectMany(t.Subjects).ToDictionary(x => x.Key, x => x.Facts));
    }

    public void Dispose()
    {
        _all.Dispose();
        _half.Dispose();
        _one.Dispose();
    }

    /// <summary>One review at a time: they share the databases and a small machine.</summary>
    public async Task<Verdict> Review(Ask ask, CancellationToken stop)
    {
        if (!await _one.WaitAsync(TimeSpan.FromSeconds(20), stop)) throw new Busy();
        try { return Work(ask); }
        finally { _one.Release(); }
    }

    static int KeyOf(object row) => (int)row.GetType().GetProperties()[0].GetValue(row)!;

    Verdict Work(Ask ask)
    {
        var task = CareTasks.Find(ask.Task);
        var kept = ask.Kept ?? [];
        var intended = (ask.Intended ?? []).ToHashSet();
        if (kept.Count > 12) throw new NotAllowed("Keep at most 12 tests.");
        if (kept.FirstOrDefault(k => !Knows(task, k)) is { } odd) throw new NotAllowed($"There is no {task.Thing} {odd.Key} with \"{odd.Fact}\".");

        Prepared before;
        try { before = new(ask.Today ?? task.Today, task.Row); }
        catch (NotAllowed e) { throw new NotAllowed("The method in use today: " + e.Message); }
        using var _ = before;
        var (was, beforeSide) = Measure(before);
        if (was.Error != "") throw new NotAllowed("The method in use today: " + was.Error);
        if (Twice(was) is { } two) throw new NotAllowed($"The method in use today lists {task.Thing} {two} twice, so there is nothing to compare with.");

        Prepared after;
        try { after = new(ask.Code, task.Row); }
        catch (NotAllowed e) { return Cannot(e.Message, beforeSide); }
        using var __ = after;
        var (now, afterSide) = Measure(after);
        if (now.Error != "") return Cannot(now.Error, beforeSide);

        var findings = new List<Finding>();
        if (Twice(now) is { } again) findings.Add(new("stop", $"{Capital(task.Thing)} {again} is on the list more than once."));
        var a = was.Rows.ToDictionary(KeyOf);
        var b = now.Rows.GroupBy(KeyOf).ToDictionary(g => g.Key, g => g.First());
        List<int> lost = [.. a.Keys.Except(b.Keys)], added = [.. b.Keys.Except(a.Keys)];
        List<int> different = [.. a.Keys.Where(k => b.TryGetValue(k, out var r) && !r.Equals(a[k]))];
        List<int> same = [.. a.Keys.Where(k => b.TryGetValue(k, out var r) && r.Equals(a[k]))];

        var facts = _facts[task.Id];
        IReadOnlyList<Fact> FactsOf(int k) => facts.TryGetValue(k, out var f) ? f : [];
        var groups = new List<Group>();
        var unexplained = 0;
        var unsettled = new Dictionary<string, int>();
        foreach (var (kind, hit) in new[] { ("lost", lost), ("added", added), ("different", different) })
        {
            if (hit.Count == 0) continue;
            var (found, rest) = Compare.Explain(hit, same, FactsOf);
            foreach (var (fact, keys) in found)
            {
                // The example must fail for this reason only, or the test would stay red after the reason is fixed.
                var others = found.Where(f => f.Fact != fact).SelectMany(f => f.Keys).ToHashSet();
                var example = keys.Where(k => !others.Contains(k)).DefaultIfEmpty(keys[0]).First();
                groups.Add(new(kind, fact.Id, keys.Count, example, intended.Contains($"{kind} {fact.Id}")));
            }
            unexplained += rest.Count;
            unsettled[kind] = hit.Count(k => !found.Any(f => f.Keys.Contains(k) && intended.Contains($"{kind} {f.Fact.Id}")));
        }

        void Rows(string kind, int all, string said)
        {
            if (all == 0) return;
            var open = unsettled[kind];
            findings.Add(open > 0
                ? new("stop", $"{open} {said}" + (open < all ? $" (and {all - open} by intention)" : "") + ".")
                : new("ok", $"{all} {said}, all by intention."));
        }
        string Of(int n) => $"of {a.Count} {task.Thing}s {(n == 1 ? "is" : "are")}";
        Rows("lost", lost.Count, $"{Of(unsettled.GetValueOrDefault("lost"))} no longer on the list");
        Rows("added", added.Count, $"{task.Thing}s are new on the list");
        Rows("different", different.Count, $"{Of(unsettled.GetValueOrDefault("different"))} listed with other values");
        if (lost.Count + added.Count + different.Count == 0)
        {
            findings.Add(was.Rows.Select(KeyOf).SequenceEqual(now.Rows.Select(KeyOf))
                ? new("ok", $"All {a.Count} {task.Thing}s are listed with the same values in the same order.")
                : new("rework", $"All {a.Count} {task.Thing}s are listed with the same values, but in another order."));
        }

        var tests = kept.Select(k => RunKept(task, k, after)).ToList();
        if (tests.Count(t => !t.Passed) is > 0 and var red) findings.Add(new("stop", $"{red} of {tests.Count} kept tests {(red == 1 ? "fails" : "fail")}."));
        else if (tests.Count > 0) findings.Add(new("ok", tests.Count == 1 ? "The kept test passes." : $"All {tests.Count} kept tests pass."));

        Speed(beforeSide, afterSide, findings);
        var word = findings.Any(f => f.Level == "stop") ? "Stop" : findings.Any(f => f.Level == "rework") ? "Send back" : "Can merge";
        var headline = findings.FirstOrDefault(f => f.Level == (word == "Stop" ? "stop" : word == "Send back" ? "rework" : "ok"))!.Text;
        var examples = different.Take(5).SelectMany(k => a[k].GetType().GetProperties()
            .Where(p => !Equals(p.GetValue(a[k]), p.GetValue(b[k])))
            .Select(p => new Changed(k, p.Name, Show(p, a[k]), Show(p, b[k])))).ToList();
        return new(word, headline, findings, beforeSide, afterSide, groups, lost.Count, added.Count, different.Count, unexplained, examples, tests,
            word == "Can merge" ? "" : Brief.Write(task, findings, groups, afterSide));
    }

    static string Show(PropertyInfo p, object row) => p.GetValue(row) switch { null => "nothing", DateOnly d => d.ToString("yyyy-MM-dd"), var v => $"{v}" };

    static string Capital(string s) => char.ToUpperInvariant(s[0]) + s[1..];

    static int? Twice(Run r) => r.Rows.GroupBy(KeyOf).FirstOrDefault(g => g.Count() > 1)?.Key;

    static Verdict Cannot(string why, Side before) =>
        new("Cannot run", why, [new("stop", why)], before, null, [], 0, 0, 0, 0, [], [], Brief.Broken(why));

    (Run, Side) Measure(Prepared p)
    {
        var all = p.On(_all, Seed.Today);
        if (all.Error != "") return (all, new(0, all.Trips, 0, all.Fetched, [], []));
        var half = p.On(_half, Seed.Today);
        return (all, new(all.Rows.Count, all.Trips, half.Trips, all.Fetched, all.Queries, p.SqlServer(Seed.Today)));
    }

    /// <summary>Speed is judged by counts that do not depend on this machine.</summary>
    static void Speed(Side before, Side after, List<Finding> findings)
    {
        var grows = after.Trips > after.TripsOnHalf + 2;
        if (grows && after.Trips > before.Trips)
            findings.Add(new("rework", $"It sends {after.Trips:N0} queries where {before.Trips:N0} {(before.Trips == 1 ? "was" : "were")} enough. Half the patients take {after.TripsOnHalf:N0}, so the number grows with the clinic."));
        else if (after.Trips < before.Trips) findings.Add(new("ok", $"{after.Trips:N0} {(after.Trips == 1 ? "query" : "queries")} instead of {before.Trips:N0}."));
        else if (grows) findings.Add(new("note", $"It still sends {after.Trips:N0} queries, and the number grows with the clinic."));
        if (after.Fetched > 2 * before.Fetched + 100)
            findings.Add(new("rework", $"It fetches {after.Fetched:N0} rows from the database where {before.Fetched:N0} were enough."));
        else if (after.Fetched * 2 < before.Fetched) findings.Add(new("ok", $"It fetches {after.Fetched:N0} rows from the database instead of {before.Fetched:N0}."));
    }

    public bool Knows(CareTask task, Kept k) => _facts[task.Id].TryGetValue(k.Key, out var facts) && facts.Any(f => f.Id == k.Fact);

    Patient Owner(CareTask task, int key) => _people.First(p => task.Subjects(p).Any(s => s.Key == key));

    /// <summary>The subject and its patient, without the patient's other orders or prescriptions.</summary>
    public Patient Alone(CareTask task, int key)
    {
        var p = Seed.Patients().First(x => x.Id == Owner(task, key).Id);
        if (task.Id == "results") { p.LabOrders.RemoveAll(o => o.Id != key); p.Prescriptions.Clear(); p.Encounters.Clear(); }
        if (task.Id == "refills") { p.Prescriptions.RemoveAll(x => x.Id != key); p.LabOrders.Clear(); p.Encounters.Clear(); }
        if (task.Id == "visits") { p.LabOrders.Clear(); p.Prescriptions.Clear(); }
        return p;
    }

    KeptResult RunKept(CareTask task, Kept k, Prepared code)
    {
        using var db = Seed.Database([Alone(task, k.Key)]);
        var r = code.On(db, Seed.Today);
        var listed = r.Rows.Any(x => KeyOf(x) == k.Key);
        return new(k.Key, k.Fact, k.Listed, r.Error == "" && listed == k.Listed, r.Error != "" ? r.Error : listed ? "on the list" : "not on the list");
    }
}

public class Busy() : Exception("Other visitors are running reviews. Try again in a moment.");
