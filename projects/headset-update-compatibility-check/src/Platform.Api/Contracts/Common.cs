using System.Text.Json;

namespace Platform.Api.Contracts;

/// <summary>What the platform stores, whichever contract a headset spoke.</summary>
public sealed record ResultValues(
    string ResultId, int StepId, string Outcome, int Score, int? Seconds,
    DateTimeOffset RecordedAt, int? HintsUsed, int? PausedSeconds);

public interface IResultBody
{
    ResultValues Values();
}

/// <summary>The answer to a result: the same for the first copy and for every repeat.</summary>
public sealed record Receipt(string ResultId, string Status, DateTimeOffset ReceivedAt);

public static class Wire
{
    public static string Name<T>(T value) where T : struct, Enum => JsonNamingPolicy.SnakeCaseLower.ConvertName(value.ToString());
}
