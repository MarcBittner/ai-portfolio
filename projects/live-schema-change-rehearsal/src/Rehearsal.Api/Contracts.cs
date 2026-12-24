namespace Rehearsal.Api;

public record Release(
    string Name, string OldVersion, string NewVersion,
    string Tables, string OldQueries, string NewQueries, string Migration);

public record Options
{
    public const string Rolling = "rolling", Window = "window";

    public Dictionary<string, long> Rows { get; init; } = new();
    public string Mode { get; init; } = Rolling;
    public double MaxBlockSeconds { get; init; } = 2;
    public double LongestQuerySeconds { get; init; } = 90;
    public double ScanRowsPerSecond { get; init; } = 1_000_000;
    public double WriteRowsPerSecond { get; init; } = 50_000;
    public double WindowMinutes { get; init; } = 30;

    public void Validate()
    {
        if (Mode is not (Rolling or Window)) throw new InputException("mode must be 'rolling' or 'window'.");
        Check(MaxBlockSeconds, 0.1, 3600, "Longest wait allowed");
        Check(LongestQuerySeconds, 0, 86400, "Longest report");
        Check(ScanRowsPerSecond, 1, 1e9, "Rows read per second");
        Check(WriteRowsPerSecond, 1, 1e9, "Rows written per second");
        Check(WindowMinutes, 0.1, 10080, "Maintenance window");
        if (Rows is null || Rows.Count > 50) throw new InputException("Give production row counts for at most 50 tables.");
        foreach (var (table, rows) in Rows) Check(rows, 0, 1e12, $"Production rows of {table}");
    }

    static void Check(double value, double min, double max, string name)
    {
        if (!(value >= min && value <= max)) throw new InputException($"{name} must be between {min} and {max}.");
    }
}

public record RehearseRequest(Release Release, Options? Options, int? CutAt);

public record PlanRequest(Release Release, Options? Options);

public record ExportRequest(string? Migration);

public record SeenLock(string Table, string Mode);

/// <summary>What one statement did to one table that existed before the migration, counted in rehearsal rows.</summary>
public record TableWork(string Table, long RehearsalRows, long Read, long Written, bool Rewritten);

public record QueryResult(string Query, bool Ok, string? Error);

public record Step
{
    public required int Index { get; init; }
    public required int Unit { get; init; }
    public required bool AfterRollout { get; init; }
    public required bool InTransaction { get; init; }
    public required string Sql { get; init; }
    public string? Why { get; init; }
    public double LockTimeoutSeconds { get; set; }
    public bool Concurrent { get; set; }
    public long BatchRows { get; set; }
    /// <summary>A plain UPDATE or DELETE: the rows it changed stay locked until COMMIT.</summary>
    public bool LocksRows { get; set; }
    public double Milliseconds { get; set; }
    public string? Error { get; set; }
    public List<SeenLock> Locks { get; set; } = [];
    public List<string> Blocked { get; set; } = [];
    public List<TableWork> Work { get; set; } = [];
    public List<QueryResult> Old { get; set; } = [];
    public List<QueryResult> New { get; set; } = [];
    public double EstimatedSeconds { get; set; }
    /// <summary>After this step the old version still runs, but no longer sees what the new version writes.</summary>
    public bool HidesNewWrites { get; set; }
}

/// <summary>One version wrote (or nobody did) and the two versions then read different values.</summary>
public record Mismatch(string? Write, string? WrittenBy, string Read, string Column, string? OldValue, string? NewValue);

public record Finding(string Kind, int? Step, int? LastStep, string Title, string Detail, string Fix);

public record CutReport(int Step, List<string> LeftBehind, List<QueryResult> Running, List<string> Recovery, bool Recovered);

public record Result
{
    public bool Ship => Findings.Count == 0;
    public List<Finding> Findings { get; set; } = [];
    public List<Step> Steps { get; set; } = [];
    public List<Mismatch> Mismatches { get; set; } = [];
    public int? FirstAfterStep { get; set; }
    public int? NoWayBackAt { get; set; }
    /// <summary>Already at the rollout the old version does not see what the new version writes.</summary>
    public bool HidesNewWrites { get; set; }
    /// <summary>Reads of the old version that no read of the new version could be compared with.</summary>
    public List<string> NotCompared { get; set; } = [];
    public int Compared { get; set; }
    public double WorstBlockSeconds { get; set; }
    /// <summary>Extra wait when a long report holds the table just as a step asks for it.</summary>
    public double WorstQueueSeconds { get; set; }
    public double TotalSeconds { get; set; }
    public Dictionary<string, long> RehearsalRows { get; set; } = new();
    public CutReport? Cut { get; set; }
}

public record Plan(string Script, List<string> Notes);

public class InputException(string message) : Exception(message);

public class BusyException() : Exception("Other rehearsals are running. Try again in a few seconds.");
