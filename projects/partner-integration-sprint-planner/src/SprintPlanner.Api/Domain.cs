namespace SprintPlanner;

public record Person(string Id, string Name, string Team, int Days);

public record Item(string Id, string Title, string Objective, string Team, int Points, int Rank,
    string? DependsOn, string? Blocker, int BlockedUntil, bool Done, bool InSprint, string? Assignee);

public record Objective(string Id, string Name, int TargetSprint);

public static class Sprints
{
    public const int Current = 14;
    static readonly DateOnly Start = new(2027, 1, 4);
    public static DateOnly Ends(int sprint) => Start.AddDays((sprint - Current) * 14 + 11);
}
