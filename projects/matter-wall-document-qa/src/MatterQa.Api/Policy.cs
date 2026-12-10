namespace MatterQa;

public record Decision(bool Allowed, string Reason);

/// <summary>
/// The set of documents one person may read at one policy version. Search accepts nothing else,
/// and only the policy store can create one, so a new surface cannot skip the permission check.
/// </summary>
public sealed class Scope
{
    internal Scope(string personId, int version, IReadOnlyList<Document> documents) =>
        (PersonId, Version, Documents) = (personId, version, documents);

    public string PersonId { get; }
    public int Version { get; }
    public IReadOnlyList<Document> Documents { get; }
}

public sealed class PolicyStore
{
    private readonly object _gate = new();
    private readonly List<Wall> _walls = [.. Corpus.InitialWalls];
    private int _version = 1;
    private int _next = Corpus.InitialWalls.Length + 1;

    public int Version { get { lock (_gate) return _version; } }
    public Wall[] Walls { get { lock (_gate) return [.. _walls]; } }

    /// <summary>Order matters: an ethical wall beats every grant.</summary>
    private Decision Decide(string personId, Document doc)
    {
        var person = Corpus.People.FirstOrDefault(p => p.Id == personId);
        if (person is null) return new(false, "unknown person");
        var matter = Corpus.Matters.First(m => m.Id == doc.MatterId);
        var wall = _walls.FirstOrDefault(w => w.PersonId == personId && w.MatterId == matter.Id);
        if (wall is not null) return new(false, $"ethical wall {wall.Id}");
        var member = matter.Members.Contains(personId);
        var group = matter.Groups.FirstOrDefault(person.Groups.Contains);
        if (!member && group is null) return new(false, "not on the matter");
        if (doc.OnlyPeople is not null && !doc.OnlyPeople.Contains(personId))
            return new(false, "document restricted to named people");
        return new(true, member ? "matter member" : $"group {group}");
    }

    public Scope ScopeFor(string personId)
    {
        lock (_gate)
            return new Scope(personId, _version, Corpus.Documents.Where(d => Decide(personId, d).Allowed).ToArray());
    }

    public Decision Explain(string personId, Document doc) { lock (_gate) return Decide(personId, doc); }

    public Wall Raise(string personId, string matterId, string reason)
    {
        lock (_gate)
        {
            var existing = _walls.FirstOrDefault(w => w.PersonId == personId && w.MatterId == matterId);
            if (existing is not null) return existing;
            var wall = new Wall($"W-{_next++}", matterId, personId, reason);
            _walls.Add(wall);
            _version++;
            return wall;
        }
    }

    public void Reset()
    {
        lock (_gate)
        {
            _walls.Clear();
            _walls.AddRange(Corpus.InitialWalls);
            _next = Corpus.InitialWalls.Length + 1;
            _version++;
        }
    }
}
