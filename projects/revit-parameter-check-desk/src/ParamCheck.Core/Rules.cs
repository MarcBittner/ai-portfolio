using System.Text.RegularExpressions;

namespace ParamCheck;

public record Finding(string Rule, long ElementId, string Category, string Level, string Problem, Change? Fix, bool Review);
public record Rule(string Id, string Title, string[] Columns);
public record CheckResult(int Elements, List<Finding> Findings, List<string> NotRun);

public static class Rules
{
    public static readonly Rule[] All =
    [
        new("duplicate-mark", "Two elements of a category share a Mark", ["Mark"]),
        new("missing-mark", "Door or window without a Mark", ["Mark"]),
        new("type-name", "Type name outside the naming standard", ["TypeName"]),
        new("door-rating", "Door rated below what its host wall needs", ["HostId", "FireRating"]),
        new("room-data", "Room without a name or number", ["RoomName", "RoomNumber"]),
    ];

    private static readonly Dictionary<string, string> Prefix = new() { ["Doors"] = "DR", ["Windows"] = "WN", ["Walls"] = "WL" };

    // An example project standard, not a building code: wall minutes to the least door minutes.
    private static readonly (int Wall, int Door)[] DoorFor = [(120, 90), (90, 60), (60, 45), (45, 45)];

    public static CheckResult Check(Model model, IReadOnlyCollection<string>? only = null)
    {
        var found = new List<Finding>();
        var notRun = new List<string>();
        foreach (var rule in All.Where(r => only is null || only.Contains(r.Id)))
        {
            var missing = rule.Columns.Where(c => !model.Has(c)).ToList();
            if (missing.Count > 0) { notRun.Add($"{rule.Title}: no {string.Join(", ", missing)} column"); continue; }
            found.AddRange(rule.Id switch
            {
                "duplicate-mark" => DuplicateMarks(model),
                "missing-mark" => MissingMarks(model),
                "type-name" => TypeNames(model),
                "door-rating" => DoorRatings(model),
                _ => Rooms(model),
            });
        }
        return new(model.Rows.Count, found, notRun);
    }

    private static Finding Make(Model m, string[] row, string rule, string problem, Change? fix, bool review = false) =>
        new(rule, m.Id(row), m.Get(row, "Category"), m.Get(row, "Level"), problem, fix, review);

    private static IEnumerable<Finding> DuplicateMarks(Model m)
    {
        var next = new Numbering(m);
        foreach (var group in m.Rows.Where(r => m.Get(r, "Mark") != "").GroupBy(r => (Category: m.Get(r, "Category"), Mark: m.Get(r, "Mark"))))
            foreach (var row in group.OrderBy(m.Id).Skip(1))
            {
                var mark = next.After(group.Key.Category, group.Key.Mark);
                yield return Make(m, row, "duplicate-mark", $"Mark {group.Key.Mark} is already on element {group.Min(m.Id)}",
                    new(m.Id(row), "Mark", group.Key.Mark, mark));
            }
    }

    private static IEnumerable<Finding> MissingMarks(Model m)
    {
        var next = new Numbering(m);
        // Start past the numbers the duplicate rule hands out, so one change list never repeats a mark.
        foreach (var f in DuplicateMarks(m)) next.Take(f.Category, f.Fix!.New);
        foreach (var row in m.Rows.Where(r => m.Get(r, "Category") is "Doors" or "Windows" && m.Get(r, "Mark").Trim() == ""))
        {
            var category = m.Get(row, "Category");
            var mark = next.After(category, category == "Doors" ? "D-100" : "W-100");
            yield return Make(m, row, "missing-mark", "No Mark", new(m.Id(row), "Mark", m.Get(row, "Mark"), mark));
        }
    }

    private static IEnumerable<Finding> TypeNames(Model m)
    {
        foreach (var row in m.Rows)
        {
            var category = m.Get(row, "Category");
            var name = m.Get(row, "TypeName");
            if (!Prefix.TryGetValue(category, out var prefix) || Regex.IsMatch(name, $"^{prefix}_[A-Za-z0-9x-]+(_[A-Za-z0-9x-]+)*$")) continue;
            var body = Regex.Replace(Regex.Replace(name.Trim(), $"^{prefix}(?![A-Za-z0-9])", "", RegexOptions.IgnoreCase), "[^A-Za-z0-9x-]+", "_").Trim('_');
            yield return Make(m, row, "type-name", $"\"{name}\" should read {prefix}_description",
                body == "" ? null : new(m.Id(row), "TypeName", name, $"{prefix}_{body}"));
        }
    }

    private static IEnumerable<Finding> DoorRatings(Model m)
    {
        foreach (var row in m.Rows.Where(r => m.Get(r, "Category") == "Doors"))
        {
            if (!long.TryParse(m.Get(row, "HostId"), out var hostId) || m.Find(hostId) is not { } wall) continue;
            var need = DoorFor.FirstOrDefault(d => Minutes(m.Get(wall, "FireRating")) >= d.Wall).Door;
            var has = m.Get(row, "FireRating");
            if (need == 0 || Minutes(has) >= need) continue;
            yield return Make(m, row, "door-rating",
                $"Wall {hostId} is rated {m.Get(wall, "FireRating")}, door is {(has == "" ? "unrated" : has)}, needs {need} min",
                new(m.Id(row), "FireRating", has, $"{need} min"), review: true);
        }
    }

    private static IEnumerable<Finding> Rooms(Model m)
    {
        foreach (var row in m.Rows.Where(r => m.Get(r, "Category") == "Rooms"))
        {
            var missing = new[] { "RoomName", "RoomNumber" }.Where(c => m.Get(row, c).Trim() == "").ToList();
            if (missing.Count > 0) yield return Make(m, row, "room-data", $"No {string.Join(" or ", missing)}: a person has to name it", null);
        }
    }

    private static int Minutes(string rating) => int.TryParse(Regex.Match(rating, @"\d+").Value, out var n) ? n : 0;

    private sealed class Numbering(Model m)
    {
        private readonly HashSet<(string, string)> used = m.Rows.Select(r => (m.Get(r, "Category"), m.Get(r, "Mark"))).ToHashSet();

        public void Take(string category, string mark) => used.Add((category, mark));

        public string After(string category, string mark)
        {
            var match = Regex.Match(mark, @"^(.*?)(\d{0,9})$");
            var (stem, digits) = (match.Groups[1].Value, match.Groups[2].Value);
            if (digits == "") stem += "-";
            var n = digits == "" ? 1L : long.Parse(digits);
            string candidate;
            do candidate = stem + (++n).ToString().PadLeft(digits.Length, '0');
            while (!used.Add((category, candidate)));
            return candidate;
        }
    }
}
