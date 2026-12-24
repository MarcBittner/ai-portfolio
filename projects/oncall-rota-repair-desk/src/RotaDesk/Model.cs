namespace RotaDesk;

public record Away(DateOnly From, DateOnly To);

public record Engineer
{
    public string Name { get; init; } = "";
    /// <summary>"employee" or "contractor".</summary>
    public string Employment { get; init; } = "employee";
    public string Zone { get; init; } = "America/New_York";
    public List<string> CanFix { get; init; } = [];
    public List<string> Learning { get; init; } = [];
    /// <summary>Apps this person can fix only from a given plan week (1-based), after cross-training.</summary>
    public Dictionary<string, int> ReadyFromWeek { get; init; } = [];
    /// <summary>Local hours the contract allows, "06:00-22:00", or "any".</summary>
    public string Window { get; init; } = "any";
    public int MaxWeeks { get; init; } = 2;
    public int MaxNightWeeks { get; init; } = 1;
    public double HoursLimit { get; init; } = 160;
    public double SupportHours { get; init; }
    public double ProjectHours { get; init; }
    public double StandbyPerWeek { get; init; }
    public double HourlyRate { get; init; }
    /// <summary>Call load carried in the eight weeks before the plan, in hours.</summary>
    public double LoadBefore { get; init; }
    public bool OnCallWeekBefore { get; init; }
    public List<Away> Away { get; init; } = [];
}

public record App
{
    public string Name { get; init; } = "";
    public string Client { get; init; } = "";
    public string Stack { get; init; } = "";
    /// <summary>P1 response promise around the clock: 15 or 60 minutes. 0 means business hours only.</summary>
    public int ResponseMinutes { get; init; } = 60;
    public double DayCalls { get; init; }
    public double NightCalls { get; init; }
    public double HoursPerCall { get; init; }
}

public record Pair(string? Primary = null, string? Secondary = null)
{
    public string? this[int role] => role == 0 ? Primary : Secondary;
    public Pair With(int role, string? name) => role == 0 ? this with { Primary = name } : this with { Secondary = name };
}

public record RotaWeek(Pair Day, Pair Night)
{
    public Pair this[int band] => band == 0 ? Day : Night;
    public RotaWeek With(int band, Pair pair) => band == 0 ? this with { Day = pair } : this with { Night = pair };
}

public record Plan
{
    public DateOnly Start { get; init; }
    public int Weeks { get; init; } = 4;
    /// <summary>The desk clock used in every sentence on screen.</summary>
    public string DeskZone { get; init; } = "America/New_York";
    /// <summary>The day shift starts at this wall-clock time in <see cref="HandoverZone"/>; nights start 12 hours later.</summary>
    public string HandoverTime { get; init; } = "08:00";
    public string HandoverZone { get; init; } = "America/New_York";
    /// <summary>Weeks already worked, counted from the start. Nothing may move them.</summary>
    public int LockedWeeks { get; init; }
    public double Budget { get; init; }
    public List<Engineer> Team { get; init; } = [];
    public List<App> Apps { get; init; } = [];
    public List<RotaWeek> Rota { get; init; } = [];
}

public record Seat(int Week, int Band, int Role);

public record Finding(string Code, string Title, string Detail, List<Seat> Seats, int Holes = 0);

public record PersonLoad(string Name, int Weeks, int NightWeeks, double CallHours, double Load, double LoadTotal,
    double HoursUsed, double HoursLimit, double Cost);

/// <summary>Who answers for one application in one shift. State is "ok", "late" (only the backup can fix it) or "nobody".</summary>
public record Cover(int Week, int Band, string App, string State, string? By);

public record CheckResult(List<Finding> Findings, List<PersonLoad> People, List<Cover> Cover, double Cost, double Budget, int Holes, int EmptySeats)
{
    public bool Ok => Findings.Count == 0;
}
