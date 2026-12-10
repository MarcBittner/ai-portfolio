using System.Collections.Concurrent;

namespace MatterQa;

public record Reply(string Status, string Answer, List<Citation> Citations, string AnsweredBy, string? Note,
    int PolicyVersion, string[] Retrieved, string[] Steps);

public record AuditEntry(DateTimeOffset At, string Person, string Surface, string Status, string[] Documents, int PolicyVersion);

/// <summary>One pipeline for every surface: scope, retrieve, draft, then re-check permissions before release.</summary>
public sealed class Assistant(PolicyStore policy)
{
    public const string NotFound = "No answer found in the documents you can open.";
    public static readonly string[] Surfaces = ["web", "word-add-in", "outlook-add-in", "desktop", "ai-assistant"];

    private readonly ConcurrentQueue<AuditEntry> _audit = new();
    public AuditEntry[] Audit => _audit.Reverse().Take(20).ToArray();

    public async Task<Reply> Ask(string personId, string surface, string question,
        Func<string, IReadOnlyList<Passage>, Task<Draft>> drafter, Action? whileDrafting = null)
    {
        var scope = policy.ScopeFor(personId);
        var steps = new List<string> { $"Scope built at policy v{scope.Version}: {scope.Documents.Count} of {Corpus.Documents.Length} documents" };
        var passages = Search.Run(scope, question);
        var retrieved = passages.Select(p => $"{p.DocId} p.{p.Page}").ToArray();
        steps.Add(passages.Count == 0 ? "Search inside scope found nothing" : $"Search inside scope: {string.Join(", ", retrieved)}");
        if (passages.Count == 0)
            return Done(personId, surface, new("not-found", NotFound, [], "no model call", null, scope.Version, [], [.. steps]));

        var draft = await drafter(question, passages);
        whileDrafting?.Invoke();
        steps.Add("Draft written from those pages only");

        var now = policy.ScopeFor(personId);
        var still = now.Documents.Select(d => d.Id).ToHashSet();
        if (passages.Any(p => !still.Contains(p.DocId)))
        {
            steps.Add($"Release check at policy v{now.Version}: access changed while drafting, answer discarded");
            return Done(personId, surface, new("withdrawn", "Your access changed while this answer was being written, so it was not shown. Ask again.",
                [], "discarded", null, now.Version, [], [.. steps]));
        }
        steps.Add($"Release check at policy v{now.Version}: still allowed");
        return Done(personId, surface, new("answered", draft.Text, draft.Citations, draft.AnsweredBy, draft.Note, now.Version, retrieved, [.. steps]));
    }

    private Reply Done(string person, string surface, Reply reply)
    {
        _audit.Enqueue(new(DateTimeOffset.UtcNow, person, surface, reply.Status,
            reply.Citations.Select(c => $"{c.DocId} p.{c.Page}").ToArray(), reply.PolicyVersion));
        while (_audit.Count > 200) _audit.TryDequeue(out _);
        return reply;
    }
}
