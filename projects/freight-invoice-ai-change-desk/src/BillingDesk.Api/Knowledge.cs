using System.Reflection;
using System.Text;

namespace BillingDesk.Api;

public sealed record Rule(string Id, string Text);
public sealed record KnowledgeFile(string Name, IReadOnlyList<Rule> Rules);

public static class Knowledge
{
    public const string FixesFile = "verified-fixes";

    public static string Resource(string name)
    {
        using var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(name)
            ?? throw new InvalidOperationException("missing resource " + name);
        return new StreamReader(stream).ReadToEnd();
    }

    public static IReadOnlyList<KnowledgeFile> Files { get; } =
    [
        .. new[] { "architecture", "billing-rules", "coding-standards" }.Select(name => new KnowledgeFile(name,
            [.. Resource("knowledge:" + name).Split('\n', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
                .Select(line => line.Split('|', 2, StringSplitOptions.TrimEntries))
                .Select(parts => new Rule(parts[0], parts[1]))]))
    ];

    public static string Skill(WorkItem item, IReadOnlyList<KnowledgeFile> files)
    {
        var text = new StringBuilder()
            .AppendLine("---")
            .AppendLine($"name: billing-{item.Id.ToLowerInvariant()}")
            .AppendLine($"description: Use when changing {item.Area} in the freight billing app.")
            .AppendLine("---")
            .AppendLine()
            .AppendLine($"# Task: {item.Title}")
            .AppendLine()
            .AppendLine(item.Request);
        foreach (var file in files)
        {
            text.AppendLine().AppendLine($"## {file.Name}");
            foreach (var rule in file.Rules) text.AppendLine($"- {rule.Id}: {rule.Text}");
        }
        return text.AppendLine().AppendLine("Run `dotnet test` before asking for review.").ToString();
    }
}
