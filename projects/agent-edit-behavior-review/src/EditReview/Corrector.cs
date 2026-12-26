using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace EditReview;

public sealed record CheckRequest(
    Change? Change, IReadOnlyList<Decision>? Decisions, string? Code = null, IReadOnlyList<string>? Dropped = null, bool UseModel = false);

/// <summary>Null means the test does not compile with that version.</summary>
public sealed record TestRow(string Name, bool FromReview, bool? Asked, bool? Old, bool? Agent, bool? Corrected, string? Message);

public sealed record CheckResult(
    string Code, bool FromModel, string Source, IReadOnlyList<Hunk> Changed, IReadOnlyList<int> RemovedEdits, IReadOnlyList<int> MixedEdits,
    Judgement? Judgement, IReadOnlyList<TestRow> Tests, IReadOnlyList<string> WrongTests, string ReviewTests, string TestFile,
    bool Ready, IReadOnlyList<string> Blocks, string Note, string Brief);

public sealed record Suggestion(string Id, bool Asked, string Why);

public sealed record Suggestions(bool FromModel, string Source, IReadOnlyList<Suggestion> Items);

public sealed partial class Corrector(Reviewer reviewer, ModelGateway model)
{
    // ---- what the ticket asked for ----

    static readonly HashSet<string> Filler =
        ["day", "days", "is", "has", "the", "count", "number", "value", "id", "date", "since", "age", "total", "type", "at", "on", "of", "in", "out", "to", "for", "and", "given", "last"];

    public async Task<Suggestions> SuggestAsync(Change change, string? visitor = null, CancellationToken stop = default)
    {
        var study = await reviewer.StudyAsync(change, stop);
        var open = study.Review.ToDecide.ToList();
        var byRule = open.Select(b => ByWords(b, study.Change.Ticket!)).ToList();
        if (open.Count == 0) return new(false, "", []);
        try
        {
            var list = string.Join("\n", open.Select((b, i) => $"{i + 1}. When {When(b)}: was {b.From}, now {b.To}."));
            var reply = await model.AskAsync(
                "You compare a software ticket with observed changes in behaviour. For each numbered change say whether the ticket asks for it. "
                + "Reply with JSON only: [{\"n\":1,\"asked\":true,\"quote\":\"exact words from the ticket\"}]. For asked=false leave quote empty.",
                $"Ticket:\n{study.Change.Ticket}\n\nChanges:\n{list}", 900, visitor, stop);
            var (items, refused) = Read(reply, open, byRule, study.Change.Ticket!);
            return new(true, refused == 0 ? "A model read the ticket. Each \"asked for\" quotes words that are in it."
                : $"A model read the ticket. For {refused} of {open.Count} its answer was missing or quoted words that are not there, so a word match was used.", items);
        }
        catch (NoModelException e) { return new(false, $"Word match between the ticket and the values involved ({e.Message}).", byRule); }
    }

    static (List<Suggestion>, int Refused) Read(string reply, List<Behaviour> open, List<Suggestion> byRule, string ticket)
    {
        var items = byRule.ToList();
        var taken = new HashSet<int>();
        try
        {
            using var json = JsonDocument.Parse(reply[reply.IndexOf('[')..(reply.LastIndexOf(']') + 1)]);
            foreach (var e in json.RootElement.EnumerateArray())
            {
                var n = e.GetProperty("n").GetInt32() - 1;
                if (n < 0 || n >= open.Count || taken.Contains(n)) continue;
                var asked = e.GetProperty("asked").GetBoolean();
                var quote = e.TryGetProperty("quote", out var q) && q.ValueKind == JsonValueKind.String ? Flat(q.GetString()!) : "";
                if (asked && (quote.Split(' ').Length < 3 || !Flat(ticket).Contains(quote, StringComparison.OrdinalIgnoreCase))) continue;
                taken.Add(n);
                items[n] = new(open[n].Id, asked, asked ? $"The ticket says \"{quote}\"." : "The model found nothing in the ticket that asks for this.");
            }
        }
        catch (Exception e) when (e is JsonException or ArgumentOutOfRangeException or KeyNotFoundException or InvalidOperationException or FormatException)
        {
            if (taken.Count == 0) throw new NoModelException("the model gave an unreadable answer");
        }
        return (items, open.Count - taken.Count);
    }

    static string Flat(string s) => Spaces().Replace(s, " ").Trim();
    [GeneratedRegex(@"\s+")] private static partial Regex Spaces();
    [GeneratedRegex(@"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+(\.\d+)?")] private static partial Regex Words();

    static string Stem(string w) => w.Length > 3 && w.EndsWith('s') ? w[..^1] : w;

    static Suggestion ByWords(Behaviour b, string ticket)
    {
        var said = Words().Matches(ticket).Select(m => Stem(m.Value.ToLowerInvariant())).ToHashSet();
        var unusual = b.Facts.Where(f => f.Unusual).ToList();
        var hits = new List<string>();
        var silent = new List<string>();
        foreach (var f in unusual)
        {
            var hit = Words().Matches(f.Name).Select(m => m.Value.ToLowerInvariant()).Where(w => !Filler.Contains(w)).Select(Stem)
                .Concat(Words().Matches(f.When).Select(m => m.Value).Where(v => char.IsDigit(v[0]))).FirstOrDefault(said.Contains);
            if (hit is null) silent.Add(f.Name); else hits.Add($"\"{hit}\"");
        }
        return silent.Count > 0 ? new(b.Id, false, $"The ticket does not mention {string.Join(" or ", silent)}.")
            : unusual.Count == 0 ? new(b.Id, false, "This is the ordinary case, and the ticket is not that specific.")
            : new(b.Id, true, $"The ticket mentions {string.Join(" and ", hits.Distinct())}.");
    }

    public static string When(Behaviour b)
    {
        var facts = b.Facts.Where(f => f.Unusual).ToList();
        return facts.Count == 0 ? "everything is ordinary" : string.Join(" and ", facts.Select(f => $"{f.Name} is {f.When}"));
    }

    // ---- correcting and checking ----

    public async Task<CheckResult> CheckAsync(CheckRequest request, string? visitor = null, CancellationToken stop = default)
    {
        var study = await reviewer.StudyAsync(request.Change ?? throw new InputException("There is no change to check."), stop);
        if (study.Review.Stuck is not null) throw new InputException("The comparison did not get to the end, so there is nothing to correct yet. Fix that input first.");
        var given = (request.Decisions ?? []).GroupBy(d => d.Id).ToDictionary(g => g.Key, g => g.Last().Asked);
        var open = study.Review.ToDecide.Count(b => !given.ContainsKey(b.Id));
        if (open > 0) throw new InputException($"{open} {(open == 1 ? "difference is" : "differences are")} not decided yet.");
        var decided = study.Review.ToDecide.Select(b => (Behaviour: b, Asked: given[b.Id])).ToList();
        var dropped = (request.Dropped ?? []).Where(d => study.Review.AgentTests.Any(t => t.Test == d)).Distinct().ToList();

        var mixed = study.Edits.Select(e => e.Id).Where(id => decided.Where(d => Owns(id, d.Behaviour)).Select(d => d.Asked).Distinct().Count() > 1).ToList();
        var remove = study.Edits.Select(e => e.Id).Where(id => !mixed.Contains(id) && decided.Any(d => Owns(id, d.Behaviour) && !d.Asked)).ToList();
        var byRule = study.Without(remove);
        var tests = CSharp.Tests(study.After, study.Leaves, decided, remove);

        Task<CheckResult> Judge(string code, bool fromModel, string source) =>
            reviewer.Alone(() => JudgeAsync(study, decided, tests, dropped, remove, mixed, byRule, code, fromModel, source, stop), stop);

        if (!string.IsNullOrWhiteSpace(request.Code))
        {
            if (request.Code.Length > Reviewer.MaxCode) throw new InputException($"The corrected code is longer than {Reviewer.MaxCode:N0} characters.");
            return await Judge(Hunks.Normal(request.Code), false, "Your version, as it stands in the box.");
        }

        var refusal = "";
        if (request.UseModel && remove.Count + mixed.Count > 0)
        {
            try
            {
                var reply = await model.AskAsync(
                    "You correct C# code after a review. Return the whole corrected file and nothing else. Keep the class, the method and its signature.",
                    Brief(study, decided, tests), 6000, visitor, stop);
                var result = await Judge(Hunks.Normal(CodeIn(reply)), true, "A model wrote this. Before you saw it, it was compiled and run: it gives the results you decided on.");
                if (Clean(result.Judgement) && result.Tests.Where(t => t.FromReview).All(t => t.Corrected == true)) return result;
                refusal = " The model's version was refused: it did not do what you decided.";
            }
            catch (NoModelException e) { refusal = $" The model was not used: {e.Message}."; }
            catch (InputException) { refusal = " The model's version was refused: it does not compile or cannot run here."; }
        }
        var what = remove.Count == 0 && mixed.Count == 0 ? "Nothing to take out: this is the agent's code."
            : (remove.Count == 0 ? "No edit could be taken out whole." : $"By a fixed rule, without a model: took out {Named(remove)} and kept the rest.")
              + (mixed.Count == 0 ? "" : $" In {Named(mixed)} there is something you want and something you do not. A rule cannot split that. Change it in the box, then press \"Check this version\".");
        return await Judge(byRule, false, what + refusal);
    }

    /// <summary>A decision binds the leading edit. Without one it binds all edits that act together.</summary>
    static bool Owns(int edit, Behaviour b) => b.Lead is { } lead ? lead == edit : b.Edits.Contains(edit);

    static bool Clean(Judgement? j) => j is not null && j.StillThere.Count + j.Lost.Count + j.New.Count == 0;

    static string CodeIn(string reply)
    {
        var m = Fence().Match(reply);
        return m.Success ? m.Groups[1].Value : reply;
    }
    [GeneratedRegex(@"```(?:csharp|cs|c#)?[ \t]*\n(.*?)```", RegexOptions.Singleline | RegexOptions.IgnoreCase)] private static partial Regex Fence();

    async Task<CheckResult> JudgeAsync(
        Study study, List<(Behaviour Behaviour, bool Asked)> decided, List<CSharp.ReviewTest> mine, List<string> dropped, List<int> remove, List<int> mixed,
        string byRule, string code, bool fromModel, string source, CancellationToken stop)
    {
        using var limit = CancellationTokenSource.CreateLinkedTokenSource(stop);
        limit.CancelAfter(TimeSpan.FromSeconds(20));
        var compiled = Compiler.Checked(code, "corrected code", limit.Token);
        var method = Shape.Methods(compiled).FirstOrDefault(m => m.Name == study.After.Method && m.ContainingType.ToDisplayString() == study.After.TypeCs)
            ?? throw new InputException($"The corrected code has no public method {study.After.TypeCs}.{study.After.Method}.");
        var signature = Shape.Read(method);
        if (signature.Returns.Kind != study.After.Returns.Kind) throw new InputException($"{signature.Method} must keep returning {study.After.Returns.Cs}.");
        if (Shape.Leaves(study.Before, study.After, signature).Count != study.Leaves.Count)
            throw new InputException("The corrected code takes an input that neither version has. Start again with it as the agent's code.");

        var variants = study.Variants.Append(new Variant("corrected", compiled.Image!, signature)).ToList();
        if (Compiler.Compile(byRule, null, limit.Token) is { Image: { } image } c)
            variants.Add(new("selective", image, Shape.Read(Shape.Methods(c).First(m => m.Name == study.After.Method))));

        var testFile = study.Change.Tests is { } t ? CSharp.Without(t, dropped) : "";
        var reviewFile = mine.Count > 0 ? CSharp.TestClass(study.After, mine) : "";
        var images = new List<TestImage>();
        foreach (var (name, version) in new[] { ("before", study.Change.Before!), ("after", study.Change.After!), ("corrected", code) })
        {
            if (study.Review.AgentTests.Count > 0 && Compiler.Compile(version, study.Change.Tests, limit.Token).Image is { } a) images.Add(new($"agent:{name}", a));
            if (reviewFile != "" && Compiler.Compile(version, reviewFile, limit.Token).Image is { } r) images.Add(new($"review:{name}", r));
        }

        var decisions = decided.Select(d => new Decision(d.Behaviour.Id, d.Asked)).ToList();
        var result = await reviewer.RunTrials(new(variants, study.Leaves, study.Pools, study.Edits.Count, Reviewer.MaxCases, images, decisions), stop);
        if (result.Stuck is { } s) throw new InputException($"With {s.What}, {s.Variant} {s.Problem}.");

        TestResult? Find(string set, string version, string test) => result.Tests.GetValueOrDefault($"{set}:{version}")?.FirstOrDefault(x => x.Test == test);
        TestRow Row(string set, string test, bool? asked)
        {
            var end = Find(set, "corrected", test);
            return new(test, set == "review", asked, Find(set, "before", test)?.Passed, Find(set, "after", test)?.Passed, end?.Passed, end?.Message);
        }
        var rows = study.Review.AgentTests.Select(x => Row("agent", x.Test, null)).Where(r => !dropped.Contains(r.Name))
            .Concat(mine.Select(m => Row("review", m.Name, m.Asked))).ToList();

        var j = result.Judgement!;
        var clean = Clean(j);
        // The code does what was decided, so an agent's test that fails now expects a result that was turned down.
        var wrong = clean ? rows.Where(r => !r.FromReview && r.Agent == true && r.Corrected == false).Select(r => r.Name).ToList() : [];
        var blocks = new List<string>();
        if (j.StillThere.Count > 0) blocks.Add($"On {N(j.StillThere.Count)} it still does something you turned down.");
        if (j.Lost.Count > 0) blocks.Add($"On {N(j.Lost.Count)} it no longer does what the ticket asks for.");
        if (j.New.Count > 0) blocks.Add($"On {N(j.New.Count)} it does something neither decided on nor seen before.");
        if (result.Partial && j.Cases < Reviewer.FewestCases) blocks.Add($"Only {N(j.Cases)} could be tried in the time allowed. That is too few to sign off.");
        foreach (var w in wrong) blocks.Add($"The agent's test {w} expects a result you turned down.");
        var failing = rows.Count(r => r.Corrected != true && !wrong.Contains(r.Name));
        if (failing > 0) blocks.Add($"{failing} {(failing == 1 ? "test fails" : "tests fail")} on the corrected code.");
        if (study.Review.TestsProblem is { } p) blocks.Add(p);

        var ready = blocks.Count == 0;
        return new(code, fromModel, source, Hunks.Diff(study.Change.After!, code), remove, mixed, j, rows, wrong, reviewFile, testFile, ready, blocks,
            Note(study, decided, j, rows, dropped, code, ready, blocks), Brief(study, decided, mine));
    }

    // ---- texts to take away ----

    static string Named(List<int> edits) => (edits.Count == 1 ? "edit " : "edits ") + string.Join(" and ", edits);

    static string N(int n) => n == 1 ? "1 input" : $"{n:N0} inputs";

    static string Line(Behaviour b) => $"When {When(b)}: {b.From} -> {b.To}";

    static string Note(
        Study study, List<(Behaviour Behaviour, bool Asked)> decided, Judgement j, List<TestRow> rows, List<string> dropped, string code, bool ready, List<string> blocks)
    {
        var s = new StringBuilder();
        var first = study.Change.Ticket!.Split('\n')[0];
        s.Append($"## {(first == "" ? $"{study.After.TypeCs}.{study.After.Method}" : first)}\n\n");
        s.Append(ready ? "Status: ready to merge.\n" : "Status: not ready.\n" + string.Concat(blocks.Select(b => $"- {b}\n")));
        s.Append("\n### What the agent changed, edit by edit\n");
        foreach (var e in study.Review.Edits)
        {
            var mine = decided.Where(d => Owns(e.Id, d.Behaviour)).ToList();
            var line = e.Hunks.SelectMany(h => h.Added.Concat(h.Removed)).Select(l => l.Trim()).Where(l => l.Length > 1).OrderBy(l => l.StartsWith("//")).FirstOrDefault() ?? "blank lines";
            s.Append($"\nEdit {e.Id}, old line {e.Hunks[0].BeforeStart}: `{line}`\n");
            if (mine.Count == 0) s.Append($"- no difference found on {study.Review.Cases:N0} inputs\n");
            foreach (var (b, asked) in mine) s.Append($"- {Line(b)}. {(asked ? "Asked for, kept." : "Not asked for, turned down.")}\n");
        }
        s.Append("\n### Checked\n");
        s.Append($"- Merged code against the old code and the decisions above on {j.Cases:N0} inputs: {j.StillThere.Count:N0} turned-down results left, {j.Lost.Count:N0} wanted results lost, {j.New.Count:N0} unseen differences.\n");
        if (j.NotJudged > 0) s.Append($"- Not judged: on {N(j.NotJudged)} an edit you split by hand meets another edit, and your decisions do not say which result is right.\n");
        s.Append($"- Tests on the merged code: {rows.Count(r => r.Corrected == true)} of {rows.Count} pass, {rows.Count(r => r.FromReview)} of them written in this review.\n");
        foreach (var d in dropped) s.Append($"- Removed the agent's test {d}: it expected a result that was turned down.\n");
        s.Append("- Not proven: inputs were sampled, not all tried.\n");
        if (code == study.Change.After) s.Append("- The merged code is the agent's code, unchanged.\n");
        return s.ToString();
    }

    static string Brief(Study study, List<(Behaviour Behaviour, bool Asked)> decided, List<CSharp.ReviewTest> tests)
    {
        var s = new StringBuilder();
        s.Append($"Your change to {study.After.TypeCs}.{study.After.Method} was reviewed by running it against the old code.\n\nTicket:\n{study.Change.Ticket}\n");
        void List(string title, bool asked)
        {
            var some = decided.Where(d => d.Asked == asked).ToList();
            if (some.Count == 0) return;
            s.Append($"\n{title}\n");
            foreach (var (b, _) in some) s.Append($"- {Line(b)}\n");
        }
        List("Keep these results. The ticket asks for them:", true);
        List("Undo these results. Nobody asked for them, so the old result must come back:", false);
        s.Append("\nDo not change anything else. Do not edit the tests below. They must all pass.\n");
        if (tests.Count > 0) s.Append($"\n```csharp\n{CSharp.TestClass(study.After, tests)}```\n");
        s.Append($"\nOld code:\n```csharp\n{study.Change.Before}```\n\nYour code:\n```csharp\n{study.Change.After}```\n");
        return s.ToString();
    }
}
