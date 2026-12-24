using System.Text;

namespace BranchMerge;

/// <summary>
/// Compares the merged file with each branch alone, case by case. If one branch changes a decision, the merged file
/// must give that branch's answer. If none does, it must give the old one. If two want different answers, a person decides.
/// </summary>
public static class Checker
{
    public const string MergedName = "Merged file";
    const int MostText = 20_000, MostLines = 600;
    static readonly SemaphoreSlim One = new(1);

    public static async Task<Report> Check(CheckRequest q, CancellationToken stop)
    {
        try
        {
            Validate(q);
            await One.WaitAsync(stop);
            try
            {
                using var clock = CancellationTokenSource.CreateLinkedTokenSource(stop);
                clock.CancelAfter(TimeSpan.FromSeconds(20));
                return await Work(q, clock.Token);
            }
            finally { One.Release(); }
        }
        catch (InputException e) { return Report.Failed(e.Problem); }
        catch (OperationCanceledException) when (!stop.IsCancellationRequested)
        {
            return Report.Failed(new("The code", 1, "The check took longer than 20 seconds. Try a smaller file."));
        }
    }

    static void Validate(CheckRequest q)
    {
        if (q.Branches is null || q.Branches.Count is < 2 or > 3) throw new InputException("Branches", 1, "The check needs two or three branches.");
        if (q.Branches.Any(b => b is null)) throw new InputException("Branches", 1, "A branch is empty.");
        if (q.Branches.Any(b => string.IsNullOrWhiteSpace(b.Name) || b.Name.Length > 40)) throw new InputException("Branches", 1, "Each branch needs a name of at most 40 characters.");
        if (q.Branches.Select(b => b.Name.Trim()).Distinct().Count() != q.Branches.Count) throw new InputException("Branches", 1, "Two branches have the same name.");
        var parts = new List<(string, string?)> { ("Base", q.Base), (MergedName, q.Merged ?? "ok") };
        foreach (Branch b in q.Branches) parts.AddRange([(b.Name, b.Code), ($"{b.Name}, tests", b.Tests ?? ""), ($"{b.Name}, ticket", b.Ticket ?? "")]);
        foreach (var (where, given) in parts)
        {
            string text = given ?? "";
            if (string.IsNullOrWhiteSpace(text) && !where.EndsWith(", tests") && !where.EndsWith(", ticket")) throw new InputException(where, 1, "This file is empty.");
            if (text.Length > MostText || TextMerge.Lines(text).Length > MostLines)
                throw new InputException(where, 1, $"This is too long. At most {MostLines} lines and {MostText:N0} characters fit.");
            PatientData.Refuse(where, text);
        }
    }

    static async Task<Report> Work(CheckRequest q, CancellationToken stop)
    {
        List<Branch> branches = q.Branches;
        int n = branches.Count;
        MergeResult merge = new(q.Base, []);
        foreach (Branch b in branches)
        {
            MergeResult next = TextMerge.Merge(q.Base, merge.Text, b.Code);
            merge = new(next.Text, [.. merge.Conflicts, .. next.Conflicts]);
        }
        bool clean = merge.Conflicts.Count == 0 || q.Merged is not null;
        string merged = q.Merged ?? merge.Text;

        var pairs = new List<(int A, int B, string? Text)>();
        for (int a = 0; a < n; a++)
            for (int b = a + 1; b < n; b++)
            {
                MergeResult m = TextMerge.Merge(q.Base, branches[a].Code, branches[b].Code);
                pairs.Add((a, b, m.Conflicts.Count == 0 ? m.Text : null));
            }

        // Order: base, each branch, each pair that merges, and the merged file last.
        IEnumerable<(string, string)> TestsOf(params int[] of) => of.Select(i => ($"{branches[i].Name}, tests", branches[i].Tests ?? ""));
        var versions = new List<(string Where, Compiled Version)> { ("Base", Compiler.Compile("Base", q.Base, [], stop)) };
        for (int i = 0; i < n; i++) versions.Add((branches[i].Name, Compiler.Compile(branches[i].Name, branches[i].Code, TestsOf(i), stop)));
        var pairAt = new int[pairs.Count];
        for (int p = 0; p < pairs.Count; p++)
        {
            pairAt[p] = -1;
            if (pairs[p].Text is null) continue;
            try
            {
                string name = $"{branches[pairs[p].A].Name} with {branches[pairs[p].B].Name}";
                versions.Add((name, Compiler.Compile(name, pairs[p].Text!, TestsOf(pairs[p].A, pairs[p].B), stop)));
                pairAt[p] = versions.Count - 1;
            }
            catch (InputException) { /* two branches that do not build together are reported as such below */ }
        }
        int before = -1; // the text merge, kept beside a repaired file to show what the repair settled
        if (q.Merged is not null && merge.Conflicts.Count == 0)
        {
            try { versions.Add(("Text merge", Compiler.Compile("Text merge", merge.Text, [], stop))); before = versions.Count - 1; }
            catch (InputException) { /* the text merge did not build, so there is nothing to compare */ }
        }
        if (clean)
        {
            try { versions.Add((MergedName, Compiler.Compile(MergedName, merged, TestsOf([.. Enumerable.Range(0, n)]), stop))); }
            catch (InputException e) { return Report.Failed(e.Problem, merged, q.Merged is null ? merge.Conflicts : []); }
        }

        string entry = Cases.FindEntry(versions[0].Version, "Base");
        List<Input> inputs = Cases.Inputs(versions, entry);
        var (cases, sampled) = Cases.Combine(inputs);
        JobResult run = await Runner.Run(new([.. versions.Select(v => v.Version.Image)], entry, inputs, cases,
            [.. Enumerable.Range(1, versions.Count - 1)]), stop);

        int last = versions.Count - 1;
        string Out(int v, int c) => run.Outcomes[run.Results[v][c]];
        Dictionary<string, string> Show(int c) => inputs.Select((x, k) => (x.Name, x.Values[cases[c][k]])).ToDictionary(x => x.Name, x => x.Item2);
        string? Expected(int[] of, int c)
        {
            var wanted = of.Select(i => Out(i + 1, c)).Where(o => o != Out(0, c)).Distinct().ToList();
            return wanted.Count switch { 0 => Out(0, c), 1 => wanted[0], _ => null };
        }

        var changes = new List<Change>();
        for (int i = 0; i < n; i++)
            changes.AddRange(Enumerable.Range(0, cases.Count).Where(c => Out(i + 1, c) != Out(0, c))
                .GroupBy(c => (Out(0, c), Out(i + 1, c)))
                .Select(g => new Change(branches[i].Name, g.Key.Item1, g.Key.Item2, g.Count(), Show(g.MinBy(c => Oddity(c))))));
        int Oddity(int c) => cases[c].Select((pick, k) => inputs[k].Kind is "bool" or "enum" ? pick * 100 : pick).Sum();

        int[] all = [.. Enumerable.Range(0, n)];
        int plain = q.Merged is null ? last : before;
        // The plain merge is part of the key, so accepting its answer does not bind cases where it was right.
        string Key(int c) => string.Join(" | ", all.Select(i => Out(i + 1, c)).Prepend(Out(0, c)).Append(plain < 0 ? "-" : Out(plain, c)));
        Finding Describe(int c, int count, bool open)
        {
            string? expected = Expected(all, c);
            return new(Key(c), expected is null ? "clash" : "surprise", count, Show(c), Out(0, c),
                all.ToDictionary(i => branches[i].Name, i => Out(i + 1, c)), Out(last, c), expected,
                q.Choices?.GetValueOrDefault(Key(c)), run.Lines[last][c] is > 0 and var line ? line : null, open, plain < 0 ? null : Out(plain, c));
        }
        bool Wrong(int v, int c) => (q.Choices?.GetValueOrDefault(Key(c)) ?? Expected(all, c)) != Out(v, c);

        // Cases are grouped by what the base, each branch and the plain merge say. A group is listed when the text merge or the
        // merged file departs from the rule, or a person chose its answer. It is open while the merged file is wrong.
        var findings = new List<Finding>();
        if (clean)
            foreach (var g in Enumerable.Range(0, cases.Count).GroupBy(Key))
            {
                List<int> wrong = [.. g.Where(c => Wrong(last, c))];
                List<int> listed = wrong.Count > 0 ? wrong
                    : [.. g.Where(c => Expected(all, c) != Out(last, c) || (plain >= 0 && Expected(all, c) != Out(plain, c)))];
                if (listed.Count > 0) findings.Add(Describe(listed.MinBy(Oddity), listed.Count, wrong.Count > 0));
            }
        var tests = new List<TestResult>();
        findings = [.. findings.OrderByDescending(f => f.Open).ThenBy(f => f.Kind == "clash").ThenByDescending(f => f.Count)];

        for (int i = 0; i < n; i++)
            foreach (TestRun t in run.Tests[i + 1])
            {
                TestRun? later = clean ? run.Tests[last].FirstOrDefault(x => x.Class == t.Class && x.Name == t.Name) : null;
                tests.Add(new(branches[i].Name, t.Name, t.Failure is null, clean && later is { Failure: null }, later?.Failure ?? t.Failure));
            }

        var pairReport = pairs.Select((p, k) =>
        {
            if (p.Text is null) return new Pair(branches[p.A].Name, branches[p.B].Name, "text", 0);
            if (pairAt[k] < 0) return new Pair(branches[p.A].Name, branches[p.B].Name, "build", 0);
            int[] of = [p.A, p.B];
            var off = Enumerable.Range(0, cases.Count).Where(c => Expected(of, c) is var e && (e is null || e != Out(pairAt[k], c))).ToList();
            string status = run.Tests[pairAt[k]].Any(t => t.Failure is not null) ? "tests"
                : off.Count == 0 ? "clean" : off.Any(c => Expected(of, c) is null) ? "clash" : "surprise";
            return new Pair(branches[p.A].Name, branches[p.B].Name, status, off.Count);
        }).ToList();

        bool ready = clean && findings.All(f => !f.Open) && tests.All(t => t.Alone && t.Merged);
        bool Green(string name) => tests.Where(t => t.Branch == name).All(t => t.Alone);
        List<string> now = ready ? [.. branches.Select(b => b.Name)]
            : pairReport.FirstOrDefault(p => p.Status == "clean" && Green(p.A) && Green(p.B)) is { } good ? [good.A, good.B]
            : branches.Where(b => Green(b.Name)).Take(1).Select(b => b.Name).ToList();
        string verdict = !clean ? "conflict" : ready ? "ready" : "hold";
        return new(verdict, null, entry, cases.Count, sampled, merged, q.Merged is null ? merge.Conflicts : [], tests, changes, findings,
            pairReport, now, clean ? Pin(findings, q.Choices, entry, versions[^1].Version, inputs) : "");
    }

    /// <summary>xUnit tests for the findings that have an answer. They fail on the merge as it was.</summary>
    static string Pin(List<Finding> findings, Dictionary<string, string>? choices, string entry, Compiled version, List<Input> inputs)
    {
        var answered = findings.Where(f => (f.Choice ?? f.Expected) is { } a && !a.StartsWith("throws ")).ToList();
        if (answered.Count == 0) return "";
        var (record, types, result) = Cases.Shape(version, entry);
        var text = new StringBuilder("public class MergeTests\n{\n");
        int n = 0;
        foreach (Finding f in answered)
        {
            string args = string.Join(", ", inputs.Where(i => types.ContainsKey(i.Name))
                .Select(i => $"{i.Name}: {Cases.Literal(i.Kind, types[i.Name], f.Example[i.Name])}"));
            string want = Cases.Literal(result.Kind, result.Type, f.Choice ?? f.Expected!);
            string label = System.Text.RegularExpressions.Regex.Replace(f.Choice ?? f.Expected!, @"\W+", "_");
            text.Append(n++ > 0 ? "\n" : "").Append($"    [Fact]\n    public void Merge_{n}_gives_{label}() =>\n        Assert.Equal({want},\n")
                .Append(record is null ? $"            {entry}({args}));\n" : $"            {entry}(new {record}({args})));\n");
        }
        return text.Append("}\n").ToString();
    }
}
