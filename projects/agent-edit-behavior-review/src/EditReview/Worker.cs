using System.Diagnostics;
using System.Globalization;
using System.Reflection;
using System.Text.Json;

namespace EditReview;

/// <summary>Runs in its own process: loads the compiled versions, feeds them the same input and compares the results.</summary>
public sealed class Worker
{
    public static readonly TimeSpan CallLimit = TimeSpan.FromSeconds(3), RunLimit = TimeSpan.FromSeconds(12);
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web);
    static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    readonly Job job;
    readonly Loaded[] versions;
    readonly Loaded before, after;
    readonly Loaded?[] without, alone;
    readonly Loaded? selective, corrected;
    readonly Random random = new(236);
    readonly Stopwatch clock = Stopwatch.StartNew();
    readonly bool negative;
    /// <summary>For each difference and input field: did the difference also show up with another value there?</summary>
    readonly Dictionary<string, bool[]> varies = [];
    string running = "", input = "";
    long started;

    public static int Run(TextReader stdin, TextWriter stdout)
    {
        var job = JsonSerializer.Deserialize<Job>(stdin.ReadToEnd(), Json)!;
        var worker = new Worker(job, stdout);
        var result = worker.Work();
        lock (worker) stdout.Write(JsonSerializer.Serialize(result, Json));
        stdout.Flush();
        return 0;
    }

    Worker(Job job, TextWriter stdout)
    {
        this.job = job;
        versions = job.Variants.Select(v => new Loaded(v, job.Leaves)).ToArray();
        Loaded? Find(string name) => versions.FirstOrDefault(v => v.Name == name);
        before = Find("before")!;
        after = Find("after")!;
        without = Enumerable.Range(1, job.Edits).Select(e => Find($"without:{e}")).ToArray();
        alone = Enumerable.Range(1, job.Edits).Select(e => Find($"alone:{e}")).ToArray();
        selective = Find("selective");
        corrected = Find("corrected");
        negative = job.Pools.SelectMany(p => p.Own.Concat(p.Other)).Any(v => v is not null && v.StartsWith('-'));
        new Thread(() => Watch(stdout)) { IsBackground = true, Priority = ThreadPriority.AboveNormal }.Start();
    }

    void Watch(TextWriter stdout)
    {
        while (true)
        {
            Thread.Sleep(100);
            var t = Volatile.Read(ref started);
            if (t == 0 || Stopwatch.GetElapsedTime(t) < CallLimit) continue;
            lock (this)
            {
                var stuck = new Stuck(running, input, $"did not finish within {CallLimit.TotalSeconds} seconds");
                stdout.Write(JsonSerializer.Serialize(new JobResult(0, true, [], new Dictionary<string, IReadOnlyList<TestResult>>(), null, stuck), Json));
                stdout.Flush();
                Environment.Exit(0);
            }
        }
    }

    // ---- running one input ----

    Outcome Call(Loaded v, string?[] values)
    {
        running = v.Name;
        input = Describe(values);
        if (job.Trace) { Console.Error.WriteLine($"@@{running}|{input}"); Console.Error.Flush(); }
        Volatile.Write(ref started, Stopwatch.GetTimestamp());
        try { return v.Run(values); }
        finally { Volatile.Write(ref started, 0); }
    }

    string Describe(string?[] values) =>
        string.Join(", ", job.Leaves.Select((l, i) => (l, i)).Where(x => Used(values, x.i)).Select(x => $"{Label(x.l)}: {values[x.i] ?? "missing"}"));

    /// <summary>With a single record as input its name says nothing, so "r.Plan" is shown as "Plan".</summary>
    string Label(Leaf l)
    {
        var path = l.Path.EndsWith(".?") ? l.Path[..^2] + " given" : l.Path;
        var root = path.IndexOf('.');
        return root > 0 && job.Leaves.All(x => x.Path.StartsWith(path[..(root + 1)])) ? path[(root + 1)..] : path;
    }

    /// <summary>False for a list slot beyond the list's length and for fields of a record that is missing.</summary>
    bool Used(string?[] values, int leaf)
    {
        var path = job.Leaves[leaf].Path;
        for (var i = 0; i < job.Leaves.Count; i++)
        {
            var p = job.Leaves[i].Path;
            if (i == leaf) continue;
            if (p.EndsWith(".?") && values[i] == "false" && path.StartsWith(p[..^2]) && path.Length > p.Length - 2 && path[p.Length - 2] is '.' or '[') return false;
            if (p.EndsWith(".Count") && path.StartsWith(p[..^6] + "[") && int.Parse(path[(p.Length - 5)..path.IndexOf(']', p.Length - 6)], Inv) >= int.Parse(values[i]!, Inv)) return false;
        }
        return true;
    }

    sealed record Seen(string Key, string From, string To, int? Lead, int[] Edits, Outcome Before, Outcome After, Outcome Instead);

    /// <summary>
    /// Null when both versions agree. Otherwise the edits behind the difference: an edit counts when the new code
    /// gives another result without it. When no single edit counts, the edits that change the old code on their own do.
    /// </summary>
    Seen? Compare(string?[] values)
    {
        Outcome b = Call(before, values), a = Call(after, values);
        if (Loaded.Same(b, a)) return null;
        var edits = new List<int>();
        var instead = b;
        for (var e = 0; e < job.Edits; e++)
            if (without[e] is { } w && Call(w, values) is var other && !Loaded.Same(other, a)) { edits.Add(e + 1); instead = other; }
        int? lead = edits.Count == 1 ? edits[0] : null;
        if (lead is null) instead = b;
        // Taking out the leading edit does not bring the old result back, so other edits act here as well.
        if (edits.Count == 0 || !Loaded.Same(instead, b))
            for (var e = 0; e < job.Edits; e++)
                if (e + 1 != lead && alone[e] is { } w && !Loaded.Same(Call(w, values), b)) edits.Add(e + 1);
        if (edits.Count == 0) edits.AddRange(Enumerable.Range(1, job.Edits));
        edits.Sort();
        var (from, to) = Kind(before.Signature.Returns, b, a);
        return new($"{lead ?? 0}/{string.Join("+", edits)}:{from}>{to}", from, to, lead, [.. edits], b, a, instead);
    }

    static (string, string) Kind(TypeSpec t, Outcome b, Outcome a)
    {
        string One(Outcome o) => o.Throws is not null ? $"throws {o.Throws}" : o.Text == "null" ? "nothing" : t.Kind switch
        {
            "enum" or "bool" => o.Text,
            "string" => t.Names!.Contains(o.Text) ? o.Text : "a text",
            "int" => o.Text == "0" ? "0" : "a number",
            "decimal" or "double" => o.Text == "0" ? "0" : "an amount",
            "date" or "datetime" => "a date",
            "list" => "a list",
            _ => "a result",
        };
        string from = One(b), to = One(a);
        if (b.Throws is not null || a.Throws is not null || b.Text == "null" || a.Text == "null") return (from, to);
        var noun = t.Kind == "int" ? "number" : "amount";
        switch (t.Kind)
        {
            case "int" or "decimal" or "double" when to != "0":
                to = (Number(a.Text) > Number(b.Text) ? "a higher " : "a lower ") + noun;
                break;
            case "date" or "datetime":
                to = string.CompareOrdinal(a.Text, b.Text) > 0 ? "a later date" : "an earlier date";
                break;
            case "string" when to == "a text": to = "a different text"; break;
            case "list": to = "a different list"; break;
            case "record":
                var fields = b.Parts.Select(p => p.Path).Union(a.Parts.Select(p => p.Path))
                    .Where(p => !Loaded.SamePart(b.Parts.FirstOrDefault(x => x.Path == p), a.Parts.FirstOrDefault(x => x.Path == p)));
                to = "a different " + string.Join(", ", fields.Select(p => p.TrimStart('.')).Take(4));
                break;
        }
        return (from, to);
    }

    static double Number(string s) => double.Parse(s, NumberStyles.Float, Inv);

    // ---- looking for differences ----

    JobResult Work()
    {
        var tests = job.Tests.ToDictionary(t => t.Name, RunTests);
        var ordinary = job.Leaves.Select((_, i) => Candidates(i).First()).ToArray();
        int Odd(string?[] values) => values.Where((v, i) => v != ordinary[i]).Count();
        var found = new Dictionary<string, (Seen Seen, string?[] Values)>();
        var shapes = new HashSet<string>();
        var frontier = new Queue<string?[]>();
        var judge = new Judge(this);
        var tried = new HashSet<string>();
        int cases = 0, repeats = 0;

        void Try(string?[] values)
        {
            if (!tried.Add(string.Join('\u0001', values.Select((v, i) => Used(values, i) ? v ?? "\u0002" : "")))) { repeats++; return; }
            (cases, repeats) = (cases + 1, 0);
            var seen = Compare(values);
            var fix = corrected is null ? null : Call(corrected, values);
            judge.Add(values, seen, fix);
            if (seen is not null && found.TryGetValue(seen.Key, out var other))
            {
                if (!varies.TryGetValue(seen.Key, out var changed)) varies[seen.Key] = changed = new bool[values.Length];
                for (var i = 0; i < values.Length; i++) changed[i] |= values[i] != other.Values[i] && Used(values, i) && Used(other.Values, i);
            }
            // Of all inputs that show the same difference, the one closest to an ordinary case explains it best.
            if (seen is not null && (!found.TryGetValue(seen.Key, out var known) || Odd(values) < Odd(known.Values))) found[seen.Key] = (seen, values);
            var shape = seen?.Key ?? Call(before, values).Text;
            if (shapes.Count < 200 && shapes.Add($"{shape}|{fix?.Text}")) frontier.Enqueue(values);
        }

        bool Time() => clock.Elapsed < RunLimit;
        Try(ordinary);
        // Two fields away from ordinary at the values the code itself names: where most limits meet.
        for (var i = 0; i < ordinary.Length; i++)
            for (var k = i + 1; k < ordinary.Length && cases < job.MaxCases / 4 && Time(); k++)
                foreach (var x in job.Pools[i].Own.Append(Candidates(i).ElementAtOrDefault(1) ?? ordinary[i]).Take(12))
                    foreach (var y in job.Pools[k].Own.Append(Candidates(k).ElementAtOrDefault(1) ?? ordinary[k]).Take(12))
                    {
                        var next = (string?[])ordinary.Clone();
                        (next[i], next[k]) = (x, y);
                        Try(next);
                    }
        for (var i = 0; i < 1500 && Time(); i++) Try(job.Leaves.Select((_, k) => Draw(k)).ToArray());
        // Every new kind of result is a starting point: change one value at a time around it.
        while (frontier.Count > 0 && cases < job.MaxCases && Time())
        {
            var start = frontier.Dequeue();
            for (var leaf = 0; leaf < job.Leaves.Count && Time(); leaf++)
                foreach (var v in Candidates(leaf).Append(Draw(leaf)).Append(Draw(leaf)))
                {
                    if (v == start[leaf]) continue;
                    var next = (string?[])start.Clone();
                    next[leaf] = v;
                    Try(next);
                }
        }
        // A rule with few possible inputs runs out of new ones. Then this stops.
        while (cases < job.MaxCases / 2 && repeats < 2000 && Time()) Try(job.Leaves.Select((_, k) => Draw(k)).ToArray());

        var list = new List<Behaviour>();
        foreach (var (seen, values) in found.Values.OrderBy(f => f.Seen.Edits.Length).ThenBy(f => f.Seen.Lead).ThenBy(f => f.Seen.Edits[0]).ThenBy(f => f.Seen.Key, StringComparer.Ordinal))
        {
            var overlap = Covered(seen.Edits, list.Where(b => !b.Overlap).Select(b => b.Edits));
            if (list.Count >= 40) break;
            list.Add(job.Decisions is null && Time() ? Explain(seen, values, overlap) : new(seen.Key, seen.Lead, seen.Edits, seen.From, seen.To, Unexplained(values, ordinary), Sample(seen, values), [], overlap));
        }
        return new(cases, !Time() || found.Count > list.Count, list, tests, corrected is null ? null : judge.Result(cases), null);
    }

    List<Condition> Unexplained(string?[] values, string?[] ordinary) =>
        Enumerable.Range(0, values.Length).Where(i => Used(values, i))
            .Select(i => new Condition(job.Leaves[i].Path, Label(job.Leaves[i]), values[i] ?? "missing", $"{values[i] ?? "missing"} (range not worked out, time ran out)", values[i] != ordinary[i], true)).ToList();

    static Example Sample(Seen s, string?[] values) => new(values, s.Before, s.After, s.Instead);

    /// <summary>True when each of these edits already shows up in a difference that involves fewer edits.</summary>
    static bool Covered(IReadOnlyList<int> edits, IEnumerable<IReadOnlyList<int>> known) =>
        edits.Count > 1 && known.Where(k => k.Count < edits.Count && k.All(edits.Contains)).SelectMany(k => k).ToHashSet().IsSupersetOf(edits);

    string? Draw(int leaf)
    {
        var p = job.Pools[leaf];
        var roll = random.Next(100);
        if (roll < 15 && p.Typical.Count > 0) return p.Typical[random.Next(p.Typical.Count)];
        if (roll < 65 && p.Own.Count > 0) return p.Own[random.Next(p.Own.Count)];
        if (roll >= 85 && job.Leaves[leaf].Kind is "int" or "decimal" or "double")
        {
            var top = (int)Math.Min(1_000_000, p.Own.Concat(p.Other).OfType<string>().Select(v => Math.Abs(Number(v))).DefaultIfEmpty(100).Max() * 1.5 + 10);
            return job.Leaves[leaf].Kind == "int" ? random.Next(top).ToString(Inv) : (random.Next(100, top * 100) / 100m).ToString(Inv);
        }
        return p.Other[random.Next(p.Other.Count)];
    }

    /// <summary>Values from the most ordinary to the least: those the tests use, then plain ones, then the ones near the code's limits.</summary>
    IEnumerable<string?> Candidates(int leaf)
    {
        var (l, p) = (job.Leaves[leaf], job.Pools[leaf]);
        string?[] plain = l.Kind switch
        {
            "bool" => l.Path.EndsWith(".?") ? ["true", "false"] : ["false", "true"],
            "enum" => [l.Names![0]],
            "int" => ["0", "1"],
            "count" => ["1", "0"],
            "decimal" or "double" => ["0", "1"],
            _ => [p.Other[0]],
        };
        return p.Typical.Concat(plain).Concat(p.Own).Concat(p.Other).Distinct().OrderBy(v => v is null);
    }

    // ---- explaining one difference ----

    Behaviour Explain(Seen seen, string?[] values, bool overlap)
    {
        values = (string?[])values.Clone();
        bool Holds(int leaf, string? v)
        {
            var next = (string?[])values.Clone();
            next[leaf] = v;
            return Compare(next)?.Key == seen.Key;
        }
        for (var pass = 0; pass < 2; pass++)
            for (var i = 0; i < values.Length; i++)
                values[i] = Candidates(i).TakeWhile(v => v != values[i]).Where(v => Holds(i, v)).Append(values[i]).First();

        var facts = new List<Condition>();
        var edges = new List<Example>();
        for (var i = 0; i < values.Length; i++)
        {
            if (!Used(values, i)) continue;
            var leaf = job.Leaves[i];
            var unusual = values[i] != Candidates(i).First();
            var tried = Candidates(i).Where(v => v != values[i]).ToList();
            var holding = tried.Where(v => Holds(i, v)).ToList();
            var when = "";
            if (values[i] is { } text && leaf.Kind is "int" or "decimal" or "double" or "date")
            {
                var (low, high, min, max) = Range(leaf.Kind, values[i]!, v => Holds(i, v));
                string Show(decimal d) => Scale(leaf.Kind, d);
                when = low == high ? (varies.TryGetValue(seen.Key, out var changed) && changed[i] ? $"{Show(low)} (other values too)" : $"exactly {Show(low)}")
                    : low == min && high == max ? "any value"
                    : high == max ? $"{Show(low)} or more"
                    : low == min && (leaf.Kind == "date" || negative) ? $"{Show(high)} or less" : $"{Show(low)} to {Show(high)}";
                if (holding.Contains(null)) when += ", or missing";
                if (holding.Any(v => v is not null && (Position(leaf.Kind, v) < low || Position(leaf.Kind, v) > high))) when += ", and some other values";
                if (unusual && low != high)
                    foreach (var edge in new[] { low == min ? (decimal?)null : low, high == max ? null : high }.OfType<decimal>().Where(e => Show(e) != values[i]))
                    {
                        var next = (string?[])values.Clone();
                        next[i] = Show(edge);
                        edges.Add(Sample(Compare(next)!, next));
                    }
            }
            else
            {
                var all = holding.Append(values[i]).Select(v => v ?? "missing").ToList();
                when = holding.Count == tried.Count ? "any value"
                    : leaf.Kind is "bool" or "enum" ? string.Join(" or ", all)
                    : holding.Count == 0 ? values[i] ?? "missing" : $"{(values[i] is null ? "missing" : $"\"{values[i]}\"")}, and some other values";
            }
            facts.Add(new(leaf.Path, Label(leaf), values[i] ?? "missing", when, unusual, holding.Count < tried.Count));
        }
        return new(seen.Key, seen.Lead, seen.Edits, seen.From, seen.To, facts, Sample(Compare(values)!, values), edges.Take(4).ToList(), overlap);
    }

    static decimal Position(string kind, string v) =>
        kind == "date" ? DateOnly.Parse(v, Inv).DayNumber : decimal.Parse(v, NumberStyles.Float, Inv);

    static string Scale(string kind, decimal d) => kind == "date" ? DateOnly.FromDayNumber((int)d).ToString("yyyy-MM-dd", Inv) : d.ToString("G29", Inv);

    /// <summary>Walks outwards from a value that shows the difference to the last value on each side that still does.</summary>
    (decimal Low, decimal High, decimal Min, decimal Max) Range(string kind, string value, Func<string, bool> holds)
    {
        var step = kind is "decimal" or "double" ? 0.01m : 1m;
        var at = Position(kind, value);
        decimal min = kind == "date" ? DateOnly.Parse("1990-01-01", Inv).DayNumber : negative ? -1_000_000 : 0;
        decimal max = kind == "date" ? DateOnly.Parse("2090-01-01", Inv).DayNumber : 1_000_000;
        decimal Edge(int side, decimal limit)
        {
            var good = at;
            for (var jump = step; ; jump *= 2)
            {
                var next = side > 0 ? Math.Min(limit, good + jump) : Math.Max(limit, good - jump);
                if (next == good) return good;
                if (holds(Scale(kind, next))) { good = next; continue; }
                var bad = next;
                while (Math.Abs(bad - good) > step)
                {
                    var middle = good + Math.Truncate((bad - good) / step / 2) * step;
                    if (middle == good) middle += side * step;
                    if (holds(Scale(kind, middle))) good = middle; else bad = middle;
                }
                return good;
            }
        }
        return (Edge(-1, Math.Min(at, min)), Edge(1, Math.Max(at, max)), Math.Min(at, min), Math.Max(at, max));
    }

    // ---- judging a corrected version ----

    sealed class Judge(Worker w)
    {
        readonly Dictionary<string, bool> decided = (w.job.Decisions ?? []).ToDictionary(d => d.Id, d => d.Asked);
        readonly List<(int? Lead, int[] Edits, bool Asked)> known = (w.job.Decisions ?? []).Select(d => (Lead(d.Id), Edits(d.Id), d.Asked)).ToList();
        int still, lost, added, open;
        Example? stillEx, lostEx, addedEx;

        public void Add(string?[] values, Seen? seen, Outcome? fix)
        {
            if (fix is null) return;
            var old = seen?.Before ?? w.Call(w.before, values);
            void Note(bool ok, ref int count, ref Example? example)
            {
                if (ok) return;
                count++;
                example ??= new(values, old, fix, old);
            }
            if (seen is null) Note(Loaded.Same(fix, old), ref added, ref addedEx);
            else if (decided.TryGetValue(seen.Key, out var asked))
            {
                if (asked) Note(Loaded.Same(fix, seen.After), ref lost, ref lostEx);
                else if (w.selective is not null && !seen.Edits.Any(Mixed)) Note(Loaded.Same(fix, w.Call(w.selective, values)), ref still, ref stillEx);
                else Note(Loaded.Same(fix, old) || Loaded.Same(fix, seen.Instead), ref still, ref stillEx);
            }
            else if (Covered(seen.Edits, known.Select(k => k.Edits)))
            {
                // Several edits act on this input. Only a clean split of wanted and unwanted edits says what is right here.
                // Otherwise the result is only counted, as long as it is one that some version already gave.
                if (seen.Edits.Any(Mixed) || w.selective is null)
                {
                    if (new[] { old, seen.After, seen.Instead }.Any(o => Loaded.Same(fix, o))) open++;
                    else Note(false, ref added, ref addedEx);
                }
                else Note(Loaded.Same(fix, w.Call(w.selective, values)), ref added, ref addedEx);
            }
            else Note(Loaded.Same(fix, old), ref added, ref addedEx);
        }

        static int? Lead(string id) => id[..id.IndexOf('/')] is "0" ? null : int.Parse(id[..id.IndexOf('/')], Inv);
        static int[] Edits(string id) => id[(id.IndexOf('/') + 1)..id.IndexOf(':')].Split('+').Select(int.Parse).ToArray();
        bool Mixed(int edit) => known.Where(k => k.Lead is null ? k.Edits.Contains(edit) : k.Lead == edit).Select(k => k.Asked).Distinct().Count() > 1;

        public Judgement Result(int cases) => new(cases, new(still, stillEx), new(lost, lostEx), new(added, addedEx), open);
    }

    // ---- xUnit tests, run by reflection ----

    IReadOnlyList<TestResult> RunTests(TestImage image)
    {
        var results = new List<TestResult>();
        running = image.Name;
        foreach (var type in Assembly.Load(Convert.FromBase64String(image.Image)).GetTypes().Where(t => t is { IsClass: true, IsAbstract: false } || t is { IsAbstract: true, IsSealed: true }))
            foreach (var m in type.GetMethods().Where(m => m.GetCustomAttribute<Xunit.FactAttribute>() is not null).OrderBy(m => m.MetadataToken))
            {
                var rows = m.GetCustomAttributes<Xunit.InlineDataAttribute>().Select(d => d.GetData(m).First()).DefaultIfEmpty([]).ToList();
                string? failure = null;
                foreach (var row in rows)
                {
                    input = $"the test {m.Name}";
                    if (job.Trace) { Console.Error.WriteLine($"@@{running}|{input}"); Console.Error.Flush(); }
                    Volatile.Write(ref started, Stopwatch.GetTimestamp());
                    try
                    {
                        var args = m.GetParameters().Select((p, i) => i < row.Length ? Fit(row[i], p.ParameterType) : p.DefaultValue).ToArray();
                        m.Invoke(m.IsStatic ? null : Activator.CreateInstance(type), args);
                    }
                    catch (Exception e)
                    {
                        var inner = e is TargetInvocationException { InnerException: { } i } ? i : e;
                        failure ??= inner.Message.ReplaceLineEndings(" ").Trim() is var text && text.Length > 160 ? text[..160] : text;
                    }
                    finally { Volatile.Write(ref started, 0); }
                }
                results.Add(new(m.Name, failure is null, failure));
            }
        return results;
    }

    static object? Fit(object? v, Type t)
    {
        t = Nullable.GetUnderlyingType(t) ?? t;
        return v is null || t.IsInstanceOfType(v) || t.IsEnum ? v : Convert.ChangeType(v, t, Inv);
    }
}
