using System.Globalization;
using System.Text.RegularExpressions;

namespace HandoffCall;

/// <summary>Reads what git log prints with --name-only, in the default layout or in the one-line layout the page suggests.</summary>
public static partial class GitLog
{
    [GeneratedRegex(@"^([0-9a-f]{4,40})\|(\d{4}-\d\d-\d\d)\|([^|]+)\|(.*)$")] private static partial Regex OneLine();
    [GeneratedRegex(@"^commit ([0-9a-f]{7,40})\b")] private static partial Regex Long();

    public sealed record Added(List<Commit> Commits, string Said);

    public static List<Commit> Parse(string text)
    {
        var found = new List<Commit>();
        string id = "", by = "", summary = "";
        DateOnly? on = null;
        var files = new List<string>();
        void Close()
        {
            if (id == "") return;
            if (on is null || by == "") throw new BadInput($"Commit {id} has no date or author.");
            found.Add(new(id, on.Value, by, Cut(summary, 300), files));
            (id, by, summary, on, files) = ("", "", "", null, []);
        }
        foreach (var raw in text.Replace("\r", "").Split('\n'))
        {
            var line = raw.TrimEnd();
            if (OneLine().Match(line) is { Success: true } m)
            {
                Close();
                if (!DateOnly.TryParseExact(m.Groups[2].Value, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var day)) throw new BadInput($"Commit {m.Groups[1].Value} has the date {m.Groups[2].Value}, which does not exist.");
                (id, on, by, summary) = (m.Groups[1].Value[..Math.Min(7, m.Groups[1].Length)], day, Cut(m.Groups[3].Value.Trim(), 100), m.Groups[4].Value.Trim());
            }
            else if (Long().Match(line) is { Success: true } n) { Close(); id = n.Groups[1].Value[..7]; }
            else if (id == "" || line == "" || line.StartsWith("Merge: ", StringComparison.Ordinal)) continue;
            else if (line.StartsWith("Author: ", StringComparison.Ordinal)) by = Cut(line[8..].Split('<')[0].Trim(), 100);
            else if (line.StartsWith("Date: ", StringComparison.Ordinal)) on = Day(line[5..].Trim()) ?? throw new BadInput($"The date of commit {id} cannot be read.");
            else if (line.StartsWith("    ", StringComparison.Ordinal)) { if (summary == "") summary = line.Trim(); }
            else if (line.Length <= 300 && files.Count < 500) files.Add(line.Trim('"'));
        }
        Close();
        if (found.Count == 0) throw new BadInput("No commits found. Paste the output of the command above, with the file names.");
        if (found.All(c => c.Files.Count == 0)) throw new BadInput("The log names no files, so nothing can be checked against it. Add --name-only to the command.");
        // git prints the newest first unless it is told to reverse.
        if (found[0].On > found[^1].On || found[0].On == found[^1].On && Long().IsMatch(text.TrimStart())) found.Reverse();
        return found;
    }

    static string Cut(string s, int n) => s.Length <= n ? s : s[..n];

    static DateOnly? Day(string s)
    {
        var parts = s.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length > 0 && DateOnly.TryParseExact(parts[0], "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var iso)) return iso;
        return parts.Length >= 5 && DateOnly.TryParseExact($"{parts[2]} {parts[1]} {parts[4]}", "d MMM yyyy", CultureInfo.InvariantCulture, DateTimeStyles.None, out var d) ? d : null;
    }

    public static Added Append(Capability c, string text)
    {
        var log = Parse(text);
        bool Same(Commit a, Commit b) => a.Id.StartsWith(b.Id, StringComparison.Ordinal) || b.Id.StartsWith(a.Id, StringComparison.Ordinal);
        var last = log.FindLastIndex(x => c.Commits.Any(k => Same(k, x)));
        var fresh = log.Skip(last + 1).DistinctBy(x => x.Id).ToList();
        if (fresh.Count == 0) throw new BadInput("The log holds nothing newer than the builds already listed.");
        var watched = fresh.Count(x => c.Criteria.Any(k => Evidence.FirstWatched(k, x.Files) is not null));
        var said = $"{fresh.Count} new {(fresh.Count == 1 ? "commit" : "commits")} added after {c.Commits[^1].Id}; {watched} {(watched == 1 ? "touches" : "touch")} files that a proof depends on."
            + (last < 0 ? " None of the builds listed here is in the log, so each commit was taken as newer." : "");
        return new([.. c.Commits, .. fresh], said);
    }
}
