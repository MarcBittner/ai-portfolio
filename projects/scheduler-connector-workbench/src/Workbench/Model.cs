namespace Workbench;

public record Settings(string Target, string SecretRef, int TimeoutMinutes, int PollSeconds, int MaxAttempts, bool PartialIsWarning)
{
    public static Settings Default(string system) => new(
        system switch { "snowflake" => "LOAD_WH.SALES.NIGHTLY_LOAD", "databricks" => "job 4471", "airflow" => "publish_marts", _ => "GL_EXTRACT" },
        $"secret://{system}/scheduler", 30, 30, 4, false);
}

public enum RemoteState { Queued, Running, Succeeded, Partial, Failed, Unknown }

public record LogLine(int Second, string Text);

public record Outcome(int ExitCode, string Result, int RemoteRuns, int RowsLoaded, bool LeftRunning, List<LogLine> Log);

public static class Exit
{
    public const int Success = 0, Failed = 1, Unreachable = 2, TimedOut = 3, Warning = 4, UnknownState = 5;

    public static string Name(int code) => code switch
    {
        Success => "Succeeded",
        Failed => "Failed",
        Unreachable => "Failed: system unreachable",
        TimedOut => "Failed: timed out",
        Warning => "Warning: rows rejected",
        _ => "Stopped: state not recognised"
    };
}
