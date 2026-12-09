namespace Underwriting.Api.Pulls;

public sealed class PullOptions
{
    public const string Section = "Pulls";

    public int TimeoutMs { get; set; } = 1500;
    public int MaxAttempts { get; set; } = 3;
    public int BackoffMs { get; set; } = 100;
    public int BreakerFailures { get; set; } = 5;
    public int BreakerOpenSeconds { get; set; } = 15;

    // At these maxima one submit can wait about 40 s (every attempt timing out); DecisionService allows 60 s.
    public bool IsValid() =>
        TimeoutMs is >= 1 and <= 5_000 &&
        MaxAttempts is >= 1 and <= 5 &&
        BackoffMs is >= 0 and <= 1_000 &&
        BreakerFailures is >= 1 and <= 100 &&
        BreakerOpenSeconds is >= 1 and <= 600;
}
