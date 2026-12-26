using System.Globalization;
using System.Text.RegularExpressions;

namespace HandoffCall;

/// <summary>Decides, per criterion and platform, whether a past run still says something about today's build.</summary>
public static class Evidence
{
    public static string Date(DateOnly d) => d.ToString("MMM d", CultureInfo.InvariantCulture);

    /// <summary>A watch is a folder, a file, or a pattern in which * stands for one path part and a pattern without a slash fits a file name.</summary>
    public static bool Matches(string watch, string file)
    {
        var w = watch.Replace('\\', '/').TrimStart('/');
        var f = file.Replace('\\', '/').TrimStart('/');
        if (!w.Contains('*'))
        {
            w = w.TrimEnd('/');
            return w.Length > 0 && (f.Equals(w, StringComparison.OrdinalIgnoreCase) || f.StartsWith(w + "/", StringComparison.OrdinalIgnoreCase));
        }
        if (!w.Contains('/')) f = f[(f.LastIndexOf('/') + 1)..];
        var parts = w.Split('/');
        var names = f.Split('/');
        return parts.Length == names.Length && parts.Zip(names).All(p => PartFits(p.First, p.Second));
    }

    static bool PartFits(string pattern, string name)
    {
        var pieces = pattern.Split('*');
        if (pieces.Length == 1) return name.Equals(pattern, StringComparison.OrdinalIgnoreCase);
        if (!name.StartsWith(pieces[0], StringComparison.OrdinalIgnoreCase)) return false;
        var at = pieces[0].Length;
        for (var i = 1; i < pieces.Length - 1; i++)
        {
            var next = name.IndexOf(pieces[i], at, StringComparison.OrdinalIgnoreCase);
            if (next < 0) return false;
            at = next + pieces[i].Length;
        }
        return name.Length - at >= pieces[^1].Length && name.EndsWith(pieces[^1], StringComparison.OrdinalIgnoreCase);
    }

    /// <summary>"macOS: agent/mac/" is watched for macOS alone; a path without a platform in front is watched for each of them.</summary>
    static string? PathFor(Criterion k, string watch, string? platform)
    {
        var only = k.Platforms.FirstOrDefault(p => watch.StartsWith(p + ":", StringComparison.OrdinalIgnoreCase));
        return only is null ? watch : platform is null || platform == only ? watch[(only.Length + 1)..].Trim() : null;
    }

    public static string? FirstWatched(Criterion k, IEnumerable<string> files, string? platform = null) =>
        files.FirstOrDefault(f => k.Watches.Any(w => PathFor(k, w, platform) is { } path && Matches(path, f)));

    static bool ClaimsFix(Commit c, string criterion) =>
        Regex.IsMatch(c.Summary, $@"\bfix(es|ed)?:? {Regex.Escape(criterion)}(?!\w)", RegexOptions.IgnoreCase);

    public static List<CriterionView> Judge(Capability c)
    {
        var order = new Dictionary<string, int>();
        for (var i = 0; i < c.Commits.Count; i++) order.TryAdd(c.Commits[i].Id, i);
        return [.. c.Criteria.Select(k => JudgeOne(c, k, order))];
    }

    static CriterionView JudgeOne(Capability c, Criterion k, Dictionary<string, int> order)
    {
        var runs = c.Runs.Where(r => r.Criteria.Contains(k.Id) && order.ContainsKey(r.Commit)).OrderBy(r => order[r.Commit]).ThenBy(r => r.On).ToList();
        var cells = k.Platforms.Select(p => JudgeCell(c, k, p, runs.Where(r => r.Platforms.Contains(p)).ToList(),
            c.Commits.Select((commit, i) => (commit, i, file: FirstWatched(k, commit.Files, p)!)).Where(x => x.file is not null).ToList(), order)).ToList();
        return new(k.Id, cells.Max(x => x.State), runs.Any(r => r.Pass), cells);
    }

    static CellView JudgeCell(Capability c, Criterion k, string platform, List<Run> runs, List<(Commit commit, int i, string file)> touching, Dictionary<string, int> order)
    {
        CellView Cell(CellState s, string why, Run? r = null, string? by = null, string? file = null) => new(k.Id, platform, s, why, r?.Id, by, file);
        string At(Run r) => $"build {r.Commit} ({Date(r.On)})";

        // A failure above the promised load says nothing about the promise.
        runs = [.. runs.Where(r => r.Pass || k.Sessions == 0 || r.Sessions <= k.Sessions)];
        if (runs.Count == 0) return Cell(CellState.NeverShown, "No run on record.");

        var live = runs.Where(r => !touching.Any(t => t.i > order[r.Commit])).ToList();
        var fail = live.LastOrDefault(r => !r.Pass);
        if (fail is not null)
        {
            var other = live.LastOrDefault(r => r.Pass && r.Sessions >= fail.Sessions);
            return other is null
                ? Cell(CellState.Failed, $"Failed on {At(fail)}{Said(fail)}.", fail)
                : Cell(CellState.Unstable, $"Failed on {At(fail)} and passed on {At(other)} with none of its files changed in between. Running it again until it passes is not proof.", fail);
        }
        var passes = live.Where(r => r.Pass).ToList();
        if (passes.Count > 0)
        {
            var big = passes.Where(r => r.Sessions >= k.Sessions).ToList();
            if (big.Count == 0)
            {
                var most = passes.MaxBy(r => r.Sessions)!;
                return Cell(CellState.SmallScale, $"Shown with {most.Sessions} sessions, promised for {k.Sessions}.", most);
            }
            var good = big.LastOrDefault(r => !OwnWork(r, touching, order));
            if (good is not null) return Cell(CellState.Holds, $"Passed on {At(good)}{Said(good)}. None of its files changed since.", good);
            return Cell(CellState.OwnWork, $"{big[^1].TestBy} wrote both the code and the test. No person has read the test.", big[^1]);
        }
        var last = runs[^1];
        var after = touching.Where(t => t.i > order[last.Commit]).ToList();
        var breaker = after[0];
        if (last.Pass)
            return Cell(CellState.Stale, $"Passed on {At(last)}. {breaker.commit.By} then changed {breaker.file} in {breaker.commit.Id} ({Date(breaker.commit.On)})"
                + (after.Count > 1 ? $", and {after.Count - 1} more {(after.Count == 2 ? "change" : "changes")} followed." : "."), last, breaker.commit.Id, breaker.file);
        var claim = after.FirstOrDefault(t => ClaimsFix(t.commit, k.Id));
        return claim.commit is null
            ? Cell(CellState.Failed, $"Failed on {At(last)}{Said(last)}. No change since says it fixes {k.Id}.", last)
            : Cell(CellState.Retest, $"Failed on {At(last)}. {claim.commit.Id} says it fixes this, but nobody ran it again.", last, claim.commit.Id, claim.file);
    }

    static string Said(Run r) => string.IsNullOrWhiteSpace(r.Result) ? "" : $": {r.Result.Trim().TrimEnd('.')}";

    static bool OwnWork(Run r, List<(Commit commit, int i, string file)> touching, Dictionary<string, int> order) =>
        Authors.IsAgent(r.TestBy) && (string.IsNullOrWhiteSpace(r.ReviewedBy) || Authors.IsAgent(r.ReviewedBy))
        && touching.Any(t => t.i <= order[r.Commit] && t.commit.By.Equals(r.TestBy, StringComparison.OrdinalIgnoreCase));
}
