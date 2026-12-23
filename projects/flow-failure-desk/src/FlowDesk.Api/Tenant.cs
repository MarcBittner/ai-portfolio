namespace FlowDesk;

/// <summary>A customer's Power Platform environment, reduced to what a flow run can trip over.</summary>
public sealed class Tenant
{
    public required string Name { get; init; }
    public Dictionary<string, Connection> Connections { get; init; } = new();
    public HashSet<string> RolePrivileges { get; init; } = new();
    public Dictionary<string, HashSet<string>> ListColumns { get; init; } = new();
    public HashSet<string> Orders { get; init; } = new();
    /// <summary>Calls the external API accepts only after this many 429 replies.</summary>
    public int ThrottledAttempts { get; init; }

    public Tenant Copy() => new()
    {
        Name = Name,
        Connections = Connections.ToDictionary(p => p.Key, p => p.Value),
        RolePrivileges = new(RolePrivileges),
        ListColumns = ListColumns.ToDictionary(p => p.Key, p => new HashSet<string>(p.Value)),
        Orders = new(Orders),
        ThrottledAttempts = ThrottledAttempts,
    };
}

public sealed record Connection(string Account, bool Expired = false);
