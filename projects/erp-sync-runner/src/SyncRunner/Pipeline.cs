using System.Text.Json;

namespace SyncRunner;

public record Retry(int MaxAttempts, int[] BackoffMs);

public record Faults(int ExtractFailures, int DropAfterRecords);

public record Pipeline(
    string Id, string Name, string Kind, Retry Retry, string[] Steps, int ApprovalBelowPercent, Faults SimulatedFaults)
{
    public static IReadOnlyList<Pipeline> Load(string path) =>
        JsonSerializer.Deserialize<List<Pipeline>>(File.ReadAllText(path), new JsonSerializerOptions(JsonSerializerDefaults.Web))!;
}

public record Attempt(int Number, bool Ok, string Message, int WaitedMs);

public record Step(string Name, List<Attempt> Attempts);

public class ErpUnavailable(string message) : Exception(message);
