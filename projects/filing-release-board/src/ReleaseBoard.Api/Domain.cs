namespace ReleaseBoard;

public record Developer(string Id, string Name, string[] Skills, int Days);

public record WorkItem(
    string Id, string Title, string Kind, string Area, string Skill, int DevDays, int QaDays,
    bool CriteriaAgreed = true, string? DependsOn = null, string? Vendor = null, bool VendorReady = false,
    bool Reviewed = false, bool Tested = false);

public record Defect(string Id, string ItemId, string Title, string Severity, bool Open = true)
{
    public bool Blocking => Open && Severity is "critical" or "high";
}

public record Area(string Name, string[] KnownBy);

public record Decision(string Call, string Note, DateTimeOffset At);

/// <summary>Items are in priority order.</summary>
public record Board(
    string Team, string Release, string ShipDate, int QaDays, string RollbackPlan,
    IReadOnlyList<Developer> Developers, IReadOnlyList<WorkItem> Items,
    IReadOnlyList<Defect> Defects, IReadOnlyList<Area> Areas, Decision? Decision = null);
