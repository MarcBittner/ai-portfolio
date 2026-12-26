namespace HandoffCall;

public enum Basis { Signed, Asked, Guess }
public enum Call { Take, Next, Later, Late, Fix, Stop }
public enum CellState { Holds, OwnWork, SmallScale, Stale, NeverShown, Retest, Unstable, Failed }

public sealed record Workspace(DateOnly Today, DateOnly Opening, DateOnly NextOpening, List<DateOnly> ClosedDays, double HoursPerDay,
    double HourlyCost, List<Lab> Labs, List<Capability> Capabilities);

public sealed record Lab(string Id, string Name);

public sealed record Capability(string Id, string Name, string About, Demand Demand, List<Commit> Commits, List<Criterion> Criteria,
    List<Run> Runs, List<Check> Checks, List<Fix> Fixes, List<Commit> Waiting);

public sealed record Demand(double Yearly, Basis Basis, string Source);

/// <summary>Oldest first; the last commit is the build that would be handed over.</summary>
public sealed record Commit(string Id, DateOnly On, string By, string Summary, List<string> Files)
{
    public bool ByAgent => Authors.IsAgent(By);
}

/// <summary>Sessions is the load promised (0 = load does not matter). Watches are the paths this proof depends on.
/// When Must is false the gap may be handed over as a named risk, at SupportHours of help after the handoff.</summary>
public sealed record Criterion(string Id, string Text, string Area, List<string> Platforms, int Sessions, List<string> Watches,
    bool Must, double SupportHours, string? Choice = null);

public sealed record Run(string Id, string Name, List<string> Criteria, List<string> Platforms, int Sessions, string Commit, DateOnly On,
    bool Pass, string Result, string TestBy, string? ReviewedBy = null);

/// <summary>A check that can still be run. Kind "review" means a person reads an agent's own test; it runs nothing.</summary>
public sealed record Check(string Id, string Name, List<string> Criteria, List<string> Platforms, int Sessions, double Hours, string? Lab,
    int LabDays, string Kind = "run");

public sealed record Fix(string Id, string Name, List<string> Criteria, double Hours, List<string> Touches);

public static class Authors
{
    public static bool IsAgent(string name) =>
        name.StartsWith("agent", StringComparison.OrdinalIgnoreCase) || name.Contains("[bot]", StringComparison.OrdinalIgnoreCase);
}

public sealed record CellView(string Criterion, string Platform, CellState State, string Reason, string? RunId, string? BrokenBy, string? File);

public sealed record CriterionView(string Id, CellState State, bool Ticked, List<CellView> Cells);

/// <summary>StartNow are the checks that need not wait for the fixes. TailDays is the time after the last fix.</summary>
public sealed record PlanView(List<string> Fixes, List<string> Checks, List<string> StartNow, List<string> Carried, double FixHours, double CheckHours,
    double SupportHours, int Days, int TailDays, string? BusiestLab, int BusiestLabDays)
{
    public double Hours => FixHours + CheckHours;
}

public sealed record WaitingView(string Commit, string Verdict, string Reason, List<string> Reopens, double ExtraHours, int ExtraDays);

public sealed record CapabilityView(string Id, Call Call, string Reason, int Ticked, int Proved, int Total, List<CriterionView> Criteria,
    PlanView? Plan, List<string> Blocked, DateOnly? Ready, DateOnly? LastMerge, int DaysShort, string? Lever, double Expected,
    double WaitCost, double CostToReady, int LostToAgents, int LostToPeople, List<WaitingView> Waiting);

public sealed record Review(string? Chosen, string Headline, List<string> Because, int WorkingDays, List<CapabilityView> Capabilities);
