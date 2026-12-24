using System.Globalization;
using System.Text;

namespace MovePlanner;

/// Reads the pasted sheet, comma or tab separated, and holds the one place where a portfolio is checked.
public static class Sheet
{
    public const int MostProjects = 12, MostPeople = 40;

    public static Portfolio Parse(string text, Rules rules)
    {
        var projects = new List<Project>();
        var people = new List<Person>();
        var lines = text.Split('\n');
        for (var n = 1; n <= lines.Length; n++)
        {
            var line = lines[n - 1].TrimEnd('\r').TrimStart('\uFEFF');
            if (string.IsNullOrWhiteSpace(line) || line.StartsWith('#')) continue;
            var c = Cells(line);
            InputException Bad(string why) => new($"Line {n}: {why}");
            double Number(int i, string what) => double.TryParse(c[i], NumberStyles.Float, CultureInfo.InvariantCulture, out var v) && double.IsFinite(v)
                ? v : throw Bad($"{what} should be a number, not \"{Short(c[i])}\".");
            int Week(int i, string what) => Number(i, what) is var v && v == Math.Floor(v) && Math.Abs(v) < 1000 ? (int)v : throw Bad($"{what} should be a whole week number.");
            bool Flag(int i, string what) => c[i].ToLowerInvariant() switch
            {
                "yes" or "y" or "true" => true,
                "no" or "n" or "false" or "" => false,
                _ => throw Bad($"{what} should be yes or no, not \"{Short(c[i])}\"."),
            };
            switch (c[0].ToLowerInvariant())
            {
                case "project" when c.Count == 10:
                    projects.Add(new Project(c[1], c[2], c[3], Number(4, "Work left"), Week(5, "Due week"), Flag(6, "Fixed date"), Number(7, "Cost per week late"), Flag(8, "Licence needed"), Flag(9, "May stop")));
                    break;
                case "person" when c.Count == 8:
                    people.Add(new Person(c[1], List(c[2]), List(c[3]), c[4], List(c[5]), c[6] == "" ? null : Week(6, "Contract end"), Flag(7, "Do not move")));
                    break;
                case "project": throw Bad($"a project line has 10 cells, this one has {c.Count}.");
                case "person": throw Bad($"a person line has 8 cells, this one has {c.Count}.");
                default: throw Bad($"starts with \"{Short(c[0])}\". Each line starts with project or person.");
            }
        }
        var p = new Portfolio(projects, people, rules);
        Check(p);
        return p;
    }

    public static void Check(Portfolio p)
    {
        static void Need(bool ok, string why) { if (!ok) throw new InputException(why); }
        Need(p.Projects.All(x => x is not null) && p.People.All(d => d is not null), "The list has an empty entry.");
        Need(p.Projects.Count is >= 1 and <= MostProjects, $"Give 1 to {MostProjects} projects. There are {p.Projects.Count}.");
        Need(p.People.Count is >= 1 and <= MostPeople, $"Give 1 to {MostPeople} people. There are {p.People.Count}.");
        foreach (var name in p.Projects.Select(x => x.Id).Concat(p.People.Select(x => x.Id)))
            Need(!string.IsNullOrWhiteSpace(name) && name.Length <= 60, "Each project and person needs a name of 1 to 60 characters.");
        Need(p.Projects.Select(x => x.Id).Distinct().Count() == p.Projects.Count, "Two projects have the same name.");
        Need(p.People.Select(x => x.Id).Distinct().Count() == p.People.Count, "Two people have the same name.");
        foreach (var x in p.Projects)
        {
            Need(x.Work is > 0 and <= 1000, $"{x.Id}: work left should be above 0 and at most 1000 person-weeks.");
            Need(x.Due is >= 1 and <= Simulation.Horizon, $"{x.Id}: due week should be 1 to {Simulation.Horizon}.");
            Need(x.LateCost is >= 0 and <= 100_000, $"{x.Id}: cost per week late should be 0 to 100000 thousand.");
            Need(x.Skill.Trim() != "" && x.Skill.Length <= 60 && x.Site.Length <= 60, $"{x.Id}: name the skill it needs, in at most 60 characters.");
        }
        foreach (var d in p.People)
        {
            Need(p.Projects.Any(x => x.Id == d.Project), $"{d.Id} works on \"{Short(d.Project)}\", which is not on the project list.");
            Need(d.Ends is null or (>= 0 and <= 1000), $"{d.Id}: contract end should be a week number or empty.");
        }
        var r = p.Rules;
        Need(r.RampNew is >= 0 and <= 26 && r.RampKnown is >= 0 and <= 26, "Learning weeks should be 0 to 26.");
        Need(r.LicenceWait is >= 0 and <= Simulation.Horizon, $"Licence wait should be 0 to {Simulation.Horizon} weeks.");
        Need(r.Teaching is >= 0 and <= 2, "Teaching loss should be 0 to 2 person-weeks.");
        Need(r.MoveCost is >= 0 and <= 100_000, "Cost of a move should be 0 to 100000 thousand.");
    }

    static string Short(string s) => s.Length > 40 ? s[..40] + "..." : s;

    static List<string> List(string cell) => [.. cell.Split(';', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries)];

    static List<string> Cells(string line)
    {
        var mark = line.Contains('\t') ? '\t' : ',';
        var cells = new List<string>();
        var cell = new StringBuilder();
        var quoted = false;
        for (var i = 0; i < line.Length; i++)
        {
            if (line[i] == '"' && quoted && i + 1 < line.Length && line[i + 1] == '"') { cell.Append('"'); i++; }
            else if (line[i] == '"') quoted = !quoted;
            else if (line[i] == mark && !quoted) { cells.Add(cell.ToString().Trim()); cell.Clear(); }
            else cell.Append(line[i]);
        }
        cells.Add(cell.ToString().Trim());
        return cells;
    }
}
