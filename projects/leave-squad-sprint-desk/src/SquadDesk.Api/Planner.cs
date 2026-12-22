namespace SquadDesk.Api;

public record Line(Story Story, bool AtRisk, string? Why, string[] Crosses);

public record Load(string Name, string Goal, int Assigned, double Capacity, bool GoalCovered, string? SuggestStory);

public record Board(
    int Sprint, int Day, int Length, int PointsDone, int PointsOpen, int PointsAtRisk, int Blocked, int Crossings,
    string[] Domains, Line[] Stories, Load[] Team);

public class Squad
{
    private readonly object _lock = new();
    private List<Story> _stories = Seed.Stories();

    public static string[] Crossings(Story s) =>
        s.Writes.Where(t => !Seed.Domains[s.Domain].Contains(t)).ToArray();

    public Board Board()
    {
        lock (_lock)
        {
            var daysLeft = Seed.Length - Seed.Day;
            var risk = new Dictionary<string, string>();
            foreach (var e in Seed.Engineers)
            {
                var capacity = e.PointsPerDay * daysLeft;
                var used = 0.0;
                foreach (var s in _stories.Where(s => s.Owner == e.Name).OrderBy(s => s.Status == "In progress" ? 0 : 1))
                {
                    if (s.Status == "Blocked") { risk[s.Id] = "blocked"; continue; }
                    used += s.Points;
                    if (used > capacity) risk[s.Id] = $"{e.Name} has {capacity:0.#} points of time left";
                }
            }

            var lines = _stories.Select(s => new Line(s, risk.ContainsKey(s.Id), risk.GetValueOrDefault(s.Id), Crossings(s))).ToArray();
            var team = Seed.Engineers.Select(e =>
            {
                var mine = _stories.Where(s => s.Owner == e.Name).ToList();
                var covered = mine.Any(s => s.Tag == e.GoalTag && s.Status != "Blocked");
                var suggest = covered ? null
                    : _stories.FirstOrDefault(s => s.Tag == e.GoalTag && s.Owner != e.Name && s.Status == "Not started")?.Id;
                return new Load(e.Name, e.Goal, mine.Sum(s => s.Points), e.PointsPerDay * daysLeft, covered, suggest);
            }).ToArray();

            return new Board(Seed.Sprint, Seed.Day, Seed.Length, Seed.PointsDone,
                _stories.Sum(s => s.Points), lines.Where(l => l.AtRisk).Sum(l => l.Story.Points),
                _stories.Count(s => s.Status == "Blocked"), lines.Count(l => l.Crosses.Length > 0),
                Seed.Domains.Keys.ToArray(), lines, team);
        }
    }

    private bool Change(string id, Func<Story, bool> allowed, Func<Story, Story?> change)
    {
        lock (_lock)
        {
            var i = _stories.FindIndex(s => s.Id == id);
            if (i < 0 || !allowed(_stories[i])) return false;
            var next = change(_stories[i]);
            if (next is null) _stories.RemoveAt(i);
            else _stories[i] = next;
            return true;
        }
    }

    public bool Unblock(string id) =>
        Change(id, s => s.Status == "Blocked", s => s with { Status = "Not started", Blocker = null, Unblock = null });

    public bool Defer(string id) => Change(id, _ => true, _ => null);

    public bool Assign(string id, string engineer) =>
        Seed.Engineers.Any(e => e.Name == engineer) && Change(id, _ => true, s => s with { Owner = engineer });

    public bool UseEvent(string id) =>
        Change(id, s => s.Event is not null && Crossings(s).Length > 0,
            s => s with { Writes = s.Writes.Where(t => Seed.Domains[s.Domain].Contains(t)).ToArray() });

    public void Reset()
    {
        lock (_lock) _stories = Seed.Stories();
    }
}
