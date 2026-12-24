namespace MovePlanner;

/// Work is in person-weeks, Due is the last week the project may finish in (week 1 is this week), LateCost is thousands a week.
public record Project(string Id, string Site, string Skill, double Work, int Due, bool Hard, double LateCost, bool Licensed, bool MayStop);

/// Ends is the last week of a contract; null for an employee.
public record Person(string Id, List<string> Skills, List<string> Licences, string Project, List<string> Knows, int? Ends, bool Locked)
{
    /// Typed lists: c# and C# are the same skill.
    public static bool Has(List<string> list, string value) => list.Contains(value, StringComparer.OrdinalIgnoreCase);
}

public record Rules(double RampNew = 4, double RampKnown = 1, int LicenceWait = 8, double Teaching = 0.5, double MoveCost = 10);

public record Portfolio(List<Project> Projects, List<Person> People, Rules Rules);

public record Move(string Person, string Project);

public record Ask(string Project, int Count);

/// Working = people who know the code this week, Learning = newcomers, Output = person-weeks done, Left = work remaining.
public record WeekRow(int Week, int Working, int Learning, double Output, double Left);

public record Landing(string Project, int? Finish, int WeeksLate, double Cost);

/// Arrives is false when the project has landed, or the contract has ended, before week Joins.
public record MoveDetail(string Person, string From, string To, int Joins, int? Productive, bool Knew, bool WaitsForLicence, bool Arrives);

public record Outcome(List<Move> Moves, List<MoveDetail> Details, List<Landing> Landings, int HardMissed, int HardWeeksLate, double LateCost, double MoveCost)
{
    public double Total => LateCost + MoveCost;
}

public record Candidate(string Person, string From, Outcome? Outcome, string? Blocked);

public record Margin(string Project, int Due, double ExtraWork);

public record PlanRequest(Portfolio Portfolio, Ask? Ask = null, int MaxMoves = 3, List<Move>? Own = null, List<Move>? Earlier = null);

public record Answer(
    string? Focus, Outcome Now, Outcome? Asked, string? AskedNote, Outcome Best, Outcome? Own, string? OwnBlocked, Outcome? Earlier, string? EarlierBlocked,
    int PlansTried, int MovesAllowed, List<Candidate> Candidates, List<Margin> Margins,
    Dictionary<string, Dictionary<string, List<WeekRow>>> Weeks);

/// The reader's own input is wrong in a way they can correct.
public class InputException(string message) : Exception(message);
