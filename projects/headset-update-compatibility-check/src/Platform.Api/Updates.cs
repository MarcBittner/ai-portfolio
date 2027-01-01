using System.Reflection;

namespace Platform.Api;

public sealed record Update(string Id, string Name, string File);

public sealed record ChangedLine(string Sign, string Text);

public static class Updates
{
    public const string Released = "released";

    public static readonly Update[] All =
    [
        new("rename-field", "Rename a field: secondsTaken becomes durationSeconds", "RenameField"),
        new("rename-keep-old", "Rename the field, and still accept the old name", "RenameKeepOld"),
        new("add-optional-field", "Add an optional field: pausedSeconds", "AddOptionalField"),
        new("require-field", "Make a field required: hintsUsed", "RequireField"),
        new("remove-value", "Take an answer value away: timed_out", "RemoveValue"),
    ];

    public static Update? Find(string? id) => All.FirstOrDefault(u => u.Id == id);

    /// <summary>The lines that differ between the released contract file and the update's, per API version.</summary>
    public static List<ChangedLine> Changes(Update update)
    {
        var before = Contract("Released");
        var after = Contract(update.File);
        var lines = new List<ChangedLine>();
        foreach (var block in before.Keys)
        {
            lines.AddRange(before[block].Except(after[block]).Select(l => new ChangedLine("-", $"{block}: {l}")));
            lines.AddRange(after[block].Except(before[block]).Select(l => new ChangedLine("+", $"{block}: {l}")));
        }
        return lines;
    }

    private static Dictionary<string, List<string>> Contract(string file)
    {
        using var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream($"contract.{file}.cs")!;
        var blocks = new Dictionary<string, List<string>>();
        var block = "";
        var inside = false;
        foreach (var line in new StreamReader(stream).ReadToEnd().Split('\n').Select(l => l.Trim()))
        {
            if (line == "// <contract>") inside = true;
            else if (line == "// </contract>") break;
            else if (!inside || line is "" or "{" or "}") continue;
            else if (line.StartsWith("public enum ") || line.StartsWith("public sealed partial class ")) blocks[block = line.Split(' ')[^1]] = [];
            else blocks[block].Add(line);
        }
        return blocks;
    }
}
