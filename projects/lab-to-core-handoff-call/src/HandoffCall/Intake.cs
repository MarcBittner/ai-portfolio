using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;

namespace HandoffCall;

public sealed class BadInput(params string[] problems) : Exception(string.Join(" ", problems))
{
    public string[] Problems { get; } = problems;
}

/// <summary>Reads a visitor's data and says in plain words what is wrong with it.</summary>
public static partial class Intake
{
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        RespectNullableAnnotations = true,
        RespectRequiredConstructorParameters = true,
        WriteIndented = false,
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase, allowIntegerValues: false) },
    };

    [GeneratedRegex("'([^']+)'")] private static partial Regex Quoted();

    public static T Read<T>(string text)
    {
        try
        {
            using (var plain = JsonDocument.Parse(text)) NoEmptyEntries(plain.RootElement, "");
            return JsonSerializer.Deserialize<T>(text, Json) ?? throw new BadInput("There is nothing in the data.");
        }
        catch (JsonException e)
        {
            var where = string.IsNullOrEmpty(e.Path) || e.Path == "$" ? "" : $" at {e.Path.TrimStart('$', '.')}";
            var names = Quoted().Matches(e.Message).Select(m => m.Groups[1].Value).Where(n => !n.Contains("HandoffCall")).ToList();
            if (e.Message.Contains("missing required", StringComparison.Ordinal)) throw new BadInput($"Something is missing{where}: {string.Join(", ", names)}.");
            var line = where == "" && e.LineNumber is { } n ? $" near line {n + 1}" : "";
            throw new BadInput($"The data cannot be read{where}{line}. Check the value, its quotes and commas.");
        }
    }

    // The serializer checks properties for null, but not the entries of a list.
    static void NoEmptyEntries(JsonElement e, string at)
    {
        if (e.ValueKind == JsonValueKind.Object) foreach (var p in e.EnumerateObject()) NoEmptyEntries(p.Value, at == "" ? p.Name : $"{at}.{p.Name}");
        if (e.ValueKind != JsonValueKind.Array) return;
        var i = 0;
        foreach (var x in e.EnumerateArray())
        {
            if (x.ValueKind == JsonValueKind.Null) throw new BadInput($"The list {at} has an empty entry at place {i + 1}.");
            NoEmptyEntries(x, $"{at}[{i++}]");
        }
    }

    public static Workspace Workspace(string text) => Checked(Read<Workspace>(text));

    public static Workspace Checked(Workspace w)
    {
        var bad = new List<string>();
        void Need(bool ok, string problem) { if (!ok && bad.Count < 8) bad.Add(problem); }
        void Text(string value, string what) => Need(value.Length is > 0 and <= 200, $"{what} needs a text of 1 to 200 characters.");
        void Unique(IEnumerable<string> ids, string what)
        {
            var twice = ids.GroupBy(x => x).FirstOrDefault(g => g.Count() > 1);
            Need(twice is null, $"{what} {twice?.Key} appears twice.");
        }

        Need(w.Opening > w.Today, "The opening must be after today.");
        Need(w.NextOpening > w.Opening, "The opening after that must be later than the first one.");
        Need(w.NextOpening.DayNumber - w.Today.DayNumber <= 800, "The openings must be within 800 days of today.");
        Need(w.HoursPerDay is >= 1 and <= 400, "Hours a day must be between 1 and 400.");
        Need(w.HourlyCost is >= 0 and <= 10_000, "The cost of an hour must be between 0 and 10,000.");
        Need(w.ClosedDays.Count <= 200 && w.Labs.Count <= 20, "At most 200 closed days and 20 labs.");
        Need(w.Capabilities.Count is >= 1 and <= 6, "Between 1 and 6 capabilities, please.");
        Unique(w.Labs.Select(l => l.Id), "Lab");
        Unique(w.Capabilities.Select(c => c.Id), "Capability");
        foreach (var l in w.Labs) Text(l.Name, $"Lab {l.Id}");
        foreach (var c in w.Capabilities)
        {
            if (bad.Count >= 8) break;
            var at = c.Name.Length > 0 ? c.Name : c.Id;
            Text(c.Name, $"Capability {c.Id}");
            Need(c.About.Length <= 400 && c.Demand.Source.Length <= 400, $"{at}: the description and the demand source take at most 400 characters.");
            Need(c.Demand.Yearly is >= 0 and <= 1e10, $"{at}: the yearly value must be between 0 and 10 billion.");
            Need(c.Commits.Count is >= 1 and <= 300, $"{at}: between 1 and 300 commits, please.");
            Need(c.Criteria.Count is >= 1 and <= 16, $"{at}: between 1 and 16 criteria, please.");
            Need(c.Criteria.Sum(k => k.Platforms.Count) <= Planner.MaxCells, $"{at}: at most {Planner.MaxCells} pairs of criterion and platform.");
            Need(c.Runs.Count <= 200, $"{at}: at most 200 runs.");
            Need(c.Checks.Count <= Planner.MaxChecks, $"{at}: at most {Planner.MaxChecks} checks.");
            Need(c.Fixes.Count <= Planner.MaxFixes, $"{at}: at most {Planner.MaxFixes} fixes.");
            Need(c.Waiting.Count <= 4, $"{at}: at most 4 waiting changes.");
            Unique(c.Commits.Concat(c.Waiting).Select(x => x.Id), $"{at}: commit");
            Unique(c.Criteria.Select(x => x.Id), $"{at}: criterion");
            Unique(c.Runs.Select(x => x.Id), $"{at}: run");
            Unique(c.Checks.Select(x => x.Id), $"{at}: check");
            Unique(c.Fixes.Select(x => x.Id), $"{at}: fix");
            var criteria = c.Criteria.Select(k => k.Id).ToHashSet();
            var platforms = c.Criteria.SelectMany(k => k.Platforms).ToHashSet();
            var commits = c.Commits.Select(m => m.Id).ToHashSet();
            void Known(IEnumerable<string> ids, string what) { foreach (var i in ids.Where(i => !criteria.Contains(i)).Take(1)) Need(false, $"{at}: {what} names the criterion {i}, which is not listed."); }
            void Places(IEnumerable<string> names, string what) { foreach (var i in names.Where(i => !platforms.Contains(i)).Take(1)) Need(false, $"{at}: {what} names the platform {i}, which no criterion asks for."); }
            foreach (var m in c.Commits.Concat(c.Waiting))
            {
                Need(m.Id.Length is > 0 and <= 40 && m.By.Length is > 0 and <= 100 && m.Summary.Length <= 300, $"{at}: commit {m.Id} needs an id, an author and a summary of at most 300 characters.");
                Need(m.Files.Count <= 500 && m.Files.All(f => f.Length <= 300), $"{at}: commit {m.Id} has more than 500 files or a path over 300 characters.");
            }
            foreach (var k in c.Criteria)
            {
                Text(k.Text, $"{at}: criterion {k.Id}");
                Need(k.Platforms.Count is >= 1 and <= 8 && k.Platforms.Distinct().Count() == k.Platforms.Count, $"{at}: criterion {k.Id} needs 1 to 8 different platforms.");
                Need(k.Watches.Count is >= 1 and <= 30 && k.Watches.All(x => x.Length is > 0 and <= 300), $"{at}: criterion {k.Id} needs 1 to 30 paths that its proof depends on.");
                Need(k.Sessions is >= 0 and <= 10_000_000, $"{at}: criterion {k.Id} has a load out of range.");
                Need(k.SupportHours is >= 0 and <= 10_000, $"{at}: criterion {k.Id} has support hours out of range.");
                Need(k.Choice is null or "prove" or "carry", $"{at}: the choice on {k.Id} is prove, carry or left out.");
            }
            foreach (var r in c.Runs)
            {
                Known(r.Criteria, $"run {r.Id}");
                Places(r.Platforms, $"run {r.Id}");
                Need(commits.Contains(r.Commit), $"{at}: run {r.Id} was made on build {r.Commit}, which is not in the commits.");
                Need(r.Sessions >= 0 && r.TestBy.Length is > 0 and <= 100 && r.Result.Length <= 300, $"{at}: run {r.Id} needs a test author, a load of 0 or more and a result of at most 300 characters.");
            }
            foreach (var q in c.Checks)
            {
                Text(q.Name, $"{at}: check {q.Id}");
                Known(q.Criteria, $"check {q.Id}");
                Places(q.Platforms, $"check {q.Id}");
                Need(q.Hours is >= 0 and <= 10_000 && q.LabDays is >= 0 and <= 400 && q.Sessions >= 0, $"{at}: check {q.Id} has hours, lab days or a load out of range.");
                Need(q.Lab is null || w.Labs.Any(l => l.Id == q.Lab), $"{at}: check {q.Id} uses the lab {q.Lab}, which is not listed.");
                Need(q.Lab is not null || q.LabDays == 0, $"{at}: check {q.Id} has lab days but no lab.");
                Need(q.Kind is "run" or "review", $"{at}: the kind of check {q.Id} is run or review.");
            }
            foreach (var f in c.Fixes)
            {
                Text(f.Name, $"{at}: fix {f.Id}");
                Known(f.Criteria, $"fix {f.Id}");
                Need(f.Hours is >= 0 and <= 10_000 && f.Touches.Count <= 100, $"{at}: fix {f.Id} has hours or files out of range.");
            }
        }
        return bad.Count > 0 ? throw new BadInput([.. bad]) : w;
    }

    public static Capability Capability(Workspace w, string id) => w.Capabilities.FirstOrDefault(c => c.Id == id) ?? throw new BadInput("Choose a capability first.");
}
