namespace CaseService;

public sealed record LegacyResult(string Status, int Attempts, IReadOnlyList<string> Log, object? Data);

// Stands in for the old case system. "flaky" times out twice, "down" never answers.
public sealed class LegacyCaseSystem(IConfiguration config)
{
    private readonly int _backoffMs = config.GetValue("BackoffMs", 200);

    public async Task<LegacyResult> Fetch(long legacyCaseId, string? simulate, CancellationToken stop)
    {
        var log = new List<string>();
        for (var attempt = 1; attempt <= 3; attempt++)
        {
            if (simulate != "down" && (simulate != "flaky" || attempt == 3))
            {
                log.Add($"attempt {attempt}: ok");
                return new LegacyResult("ok", attempt, log, new
                {
                    caseId = legacyCaseId,
                    opened = "2026-03-14",
                    lastIrsTranscript = "2026-11-02",
                    notes = "Migrated record. CaseID kept for correlation.",
                });
            }
            var wait = attempt < 3 ? _backoffMs * (1 << (attempt - 1)) / 2 : 0;
            log.Add(wait > 0 ? $"attempt {attempt}: timeout, retry in {wait} ms" : $"attempt {attempt}: timeout, giving up");
            await Task.Delay(wait, stop);
        }
        return new LegacyResult("unavailable", 3, log, null);
    }
}
