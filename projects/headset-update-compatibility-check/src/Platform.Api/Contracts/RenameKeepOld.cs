namespace Platform.Api.Contracts.RenameKeepOld;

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
    public int? DurationSeconds { get; init; }
    public int? SecondsTaken { get; init; }
    public required DateTimeOffset RecordedAt { get; init; }
    public int? HintsUsed { get; init; }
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
}
// </contract>

public sealed partial class ResultV1 : IResultBody
{
    public ResultValues Values() => new(ResultId, StepId, Wire.Name(Outcome), Score, DurationSeconds ?? SecondsTaken, RecordedAt, HintsUsed, null);
}

public sealed partial class ResultV2 : IResultBody
{
    public ResultValues Values() => new(ResultId, StepId, Wire.Name(Outcome), Score, DurationSeconds, RecordedAt, HintsUsed, null);
}
