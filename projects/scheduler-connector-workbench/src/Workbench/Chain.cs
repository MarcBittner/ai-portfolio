namespace Workbench;

public record Step(string Name, string System, string State, int? ExitCode, int RemoteRuns, string Detail);

public static class Chain
{
    private static readonly (string Name, string System)[] Plan =
    [
        ("Extract the general ledger", "erp"), ("Load the warehouse", "snowflake"),
        ("Rebuild the margin tables", "databricks"), ("Publish the morning report", "airflow")
    ];

    /// <summary>Each step starts only if the one before it ended 0 or 4.</summary>
    public static async Task<List<Step>> Run(int failAt, string fault)
    {
        var steps = new List<Step>();
        var open = true;
        for (var i = 0; i < Plan.Length; i++)
        {
            var (name, system) = Plan[i];
            if (!open)
            {
                steps.Add(new(name, system, "Not started", null, 0, "Waiting on the step above."));
                continue;
            }
            var settings = Settings.Default(system) with { PartialIsWarning = true };
            var result = await Engine.Run(Connector.Get_(system), settings, i == failAt ? fault : "none", $"nightly-{i + 1}");
            open = result.ExitCode is Exit.Success or Exit.Warning;
            steps.Add(new(name, system, result.Result, result.ExitCode, result.RemoteRuns, result.Log[^1].Text));
        }
        return steps;
    }
}
