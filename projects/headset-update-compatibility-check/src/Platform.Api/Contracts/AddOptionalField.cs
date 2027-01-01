namespace Platform.Api.Contracts.AddOptionalField;

// <contract>
public enum Outcome
{
    Correct,
    Incorrect,
    Prompted,
    TimedOut,
}

public sealed partial class ResultV1
{
    public required string ResultId { get; init; }
    public required int StepId { get; init; }
    public required Outcome Outcome { get; init; }
    public required int Score { get; init; }
    public required int SecondsTaken { get; init; }
    public required DateTimeOffset RecordedAt { get; init; }
    public int? HintsUsed { get; init; }
    public int? PausedSeconds { get; init; }
}

public sealed partial class ResultV2
{
    public required string ResultId { get; init; }
    public required int StepId { get; init; }
    public required Outcome Outcome { get; init; }
    public required int Score { get; init; }
    public required int DurationSeconds { get; init; }
    public required DateTimeOffset RecordedAt { get; init; }
    public int? HintsUsed { get; init; }
    public int? PausedSeconds { get; init; }
}
// </contract>

public sealed partial class ResultV1 : IResultBody
{
    public ResultValues Values() => new(ResultId, StepId, Wire.Name(Outcome), Score, SecondsTaken, RecordedAt, HintsUsed, PausedSeconds);
}

public sealed partial class ResultV2 : IResultBody
{
    public ResultValues Values() => new(ResultId, StepId, Wire.Name(Outcome), Score, DurationSeconds, RecordedAt, HintsUsed, PausedSeconds);
}
