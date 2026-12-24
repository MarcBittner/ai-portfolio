namespace Rehearsal;

public enum Route { Worker, Flow }
public enum Write { LookupThenWrite, Upsert, UpsertMultiple }
public enum Logic { InSave, BulkPlugin, AfterLoad }
public enum Throttle { HonourRetryAfter, FixedRetries }
public enum FailedRows { Park, SplitAndReplay }

public sealed record Job
{
    public string Name { get; init; } = "Integration";
    public string Table { get; init; } = "salesorder";
    public int Changes { get; init; } = 1000;
    public int ChangedTwice { get; init; }
    public string StartsAt { get; init; } = "22:00";
    public double ArriveOverMinutes { get; init; }
    public double DeadlineMinutes { get; init; } = 60;
    public double LogicMsPerRow { get; init; }
    public bool LogicCanWait { get; init; }
    public int AllowedAppUsers { get; init; } = 1;
    public int LostReplyEvery { get; init; }
    public double OutageAtMinute { get; init; }
    public double OutageMinutes { get; init; }
    public int EarlyRows { get; init; }
    public double ParentDelayMinutes { get; init; } = 15;
}

public sealed record Design
{
    public Route Route { get; init; }
    public Write Write { get; init; }
    public int BatchSize { get; init; } = 1;
    public int Parallel { get; init; } = 8;
    public int AppUsers { get; init; } = 1;
    public Logic Logic { get; init; }
    public bool Lanes { get; init; }
    public Throttle Throttle { get; init; }
    public FailedRows FailedRows { get; init; }

    public int RowsPerRequest => Write == Write.UpsertMultiple ? BatchSize : 1;
}

/// <summary>Platform limits and timings. The first five are published platform limits, the rest are estimates to replace with measurements.</summary>
public sealed record Assumptions
{
    public int RequestsPerWindow { get; init; } = 6000;
    public double ExecSecondsPerWindow { get; init; } = 1200;
    public int ConcurrentRequests { get; init; } = 52;
    public double SaveTimeoutSeconds { get; init; } = 120;
    public int FlowRequestsPerDay { get; init; } = 40000;
    public int FlowActionsPerRow { get; init; } = 3;
    public double RequestMs { get; init; } = 30;
    public double SingleRowMs { get; init; } = 45;
    public double BulkRowMs { get; init; } = 12;
    public double LookupMs { get; init; } = 15;
    public double NetworkMs { get; init; } = 40;
    public double FlowOverheadMs { get; init; } = 1200;
    public double BulkLogicPercent { get; init; } = 15;
    public double ReplyTimeoutSeconds { get; init; } = 100;
    public double ReplayEveryMinutes { get; init; } = 10;
    public double DaysFlow { get; init; } = 3;
    public double DaysWorker { get; init; } = 6;
    public double DaysAlternateKey { get; init; } = 1;
    public double DaysBulkWrite { get; init; } = 2;
    public double DaysLanes { get; init; } = 1.5;
    public double DaysSplitReplay { get; init; } = 2;
    public double DaysBulkPlugin { get; init; } = 5;
    public double DaysCatchUp { get; init; } = 3;
    public double DaysPerExtraUser { get; init; } = 0.5;
}

public sealed record Outcome
{
    public double FinishedMinute { get; init; }
    public double WorstDelayMinutes { get; init; }
    public bool Finished { get; init; }
    public int Records { get; init; }
    public int Missing { get; init; }
    public int Duplicates { get; init; }
    public int Stale { get; init; }
    public int Late { get; init; }
    public int Throttled { get; init; }
    public int Requests { get; init; }
    public int LogicStillToRun { get; init; }
    public string? MissingWhy { get; init; }
    public int? MissingKey { get; init; }
    public int? DuplicateKey { get; init; }
    public int? StaleKey { get; init; }
    public int? LateKey { get; init; }
    public int[] Series { get; init; } = [];
    public double SeriesStepMinutes { get; init; }
    public bool Passes => Finished && Missing == 0 && Duplicates == 0 && Stale == 0 && Late == 0;
}

public sealed record TraceLine(double Minute, string Actor, string Text, string Result, string Note);
