namespace GaDesk;

public enum WoStatus { Open, Done, Deferred }

public sealed record User(string Id, string Name, string Role, string[] Scopes);

public sealed class WorkOrder
{
    public required string Id { get; init; }
    public required string Vessel { get; init; }
    public required string Equipment { get; init; }
    public required string Title { get; init; }
    public DateOnly Due { get; set; }
    public WoStatus Status { get; set; }
}

public sealed record Certificate(string Id, string Vessel, string Name, DateOnly Expires);

public sealed class Approval
{
    public required string Id { get; init; }
    public required string Proposer { get; init; }
    public required string WorkOrderId { get; init; }
    public required string Action { get; init; }
    public DateOnly? NewDue { get; init; }
    public string Status { get; set; } = "pending";
    public string? DecidedBy { get; set; }
}

public sealed class Store
{
    public static readonly DateOnly Today = new(2026, 12, 20);

    public static readonly User[] Users =
    [
        new("ana", "Ana", "Chief engineer", ["records.read", "report.run", "workorder.write"]),
        new("ben", "Ben", "Deckhand", ["records.read"]),
        new("cara", "Cara", "Shore superintendent", ["records.read", "report.run", "workorder.write"]),
    ];

    public object Gate { get; } = new();
    public int Version { get; private set; }
    public List<WorkOrder> Orders { get; } = SeedOrders();

    static List<WorkOrder> SeedOrders() =>
    [
        new() { Id = "WO-1001", Vessel = "Harbour Lynx", Equipment = "Main engine 1", Title = "Replace fuel injector seals", Due = new(2026, 12, 12), Status = WoStatus.Open },
        new() { Id = "WO-1002", Vessel = "Northern Reach", Equipment = "Tow winch", Title = "Inspect winch brake bands", Due = new(2026, 12, 18), Status = WoStatus.Open },
        new() { Id = "WO-1003", Vessel = "Northern Reach", Equipment = "Main engine 2", Title = "Change lube oil filter", Due = new(2026, 12, 27), Status = WoStatus.Open },
        new() { Id = "WO-1004", Vessel = "Cedar Point", Equipment = "Fire pump", Title = "Test fire pump pressure", Due = new(2026, 12, 23), Status = WoStatus.Open },
        new() { Id = "WO-1005", Vessel = "Harbour Lynx", Equipment = "Steering gear", Title = "Grease rudder bearings", Due = new(2026, 12, 5), Status = WoStatus.Open },
        new() { Id = "WO-1006", Vessel = "Cedar Point", Equipment = "Generator 2", Title = "Service generator", Due = new(2026, 12, 30), Status = WoStatus.Open },
        new() { Id = "WO-1007", Vessel = "Harbour Lynx", Equipment = "Bilge system", Title = "Clean bilge alarm sensor", Due = new(2026, 11, 30), Status = WoStatus.Done },
    ];

    public List<Certificate> Certs { get; } =
    [
        new("C-01", "Harbour Lynx", "Safety Management Certificate", new(2027, 1, 9)),
        new("C-02", "Northern Reach", "Load Line Certificate", new(2026, 12, 29)),
        new("C-03", "Cedar Point", "Radio Licence", new(2027, 6, 1)),
        new("C-04", "Northern Reach", "Oil Pollution Prevention Certificate", new(2027, 2, 3)),
    ];

    public List<Approval> Approvals { get; } = [];
    public List<string> Audit { get; } = [];
    public Ledger? Ledger { get; set; }
    public HashSet<string> Signoffs { get; } = [];
    public Dictionary<string, AgentReply> Cache { get; } = [];

    public void Reset()
    {
        Orders.Clear();
        Orders.AddRange(SeedOrders());
        Approvals.Clear();
        Audit.Clear();
        Signoffs.Clear();
        Ledger?.Clear();
        Cache.Clear();
        Version++;
    }

    void Log(string line)
    {
        Audit.Add(line);
        Ledger?.Append(line);
    }

    public static User? FindUser(string? id) => Users.FirstOrDefault(u => u.Id == id);

    public Approval Propose(string proposer, string workOrderId, string action, DateOnly? newDue)
    {
        var ap = new Approval
        {
            Id = $"AP-{Approvals.Count + 1}",
            Proposer = proposer,
            WorkOrderId = workOrderId,
            Action = action,
            NewDue = newDue,
        };
        Approvals.Add(ap);
        Log($"{proposer} proposed {action} on {workOrderId} ({ap.Id}); nothing written");
        return ap;
    }

    public (string Outcome, string Message) Decide(string approvalId, User by, bool approve)
    {
        var ap = Approvals.FirstOrDefault(a => a.Id == approvalId);
        if (ap is null) return ("failed", "no such approval");
        if (!by.Scopes.Contains("workorder.write"))
        {
            Log($"{by.Id} was refused a decision on {ap.Id}: missing workorder.write");
            return ("denied", $"{by.Name} ({by.Role}) may not approve changes");
        }
        if (ap.Status != "pending") return ("failed", $"{ap.Id} is already {ap.Status}");
        ap.DecidedBy = by.Id;
        if (!approve)
        {
            ap.Status = "rejected";
            Log($"{by.Id} rejected {ap.Id}; nothing written");
            return ("ok", $"{ap.Id} rejected, work order unchanged");
        }
        var wo = Orders.First(o => o.Id == ap.WorkOrderId);
        if (ap.Action == "complete") wo.Status = WoStatus.Done;
        else
        {
            wo.Status = WoStatus.Deferred;
            wo.Due = ap.NewDue ?? wo.Due.AddDays(7);
        }
        ap.Status = "approved";
        Version++;
        Log($"{by.Id} approved {ap.Id}: {wo.Id} is now {wo.Status}, due {wo.Due:yyyy-MM-dd}");
        return ("ok", $"{ap.Id} approved: {wo.Id} is now {wo.Status}");
    }

    public static readonly string[] SignoffRoles = ["Product", "UX", "QA"];

    public (string Outcome, string Message) Sign(string role, User by)
    {
        if (!SignoffRoles.Contains(role)) return ("failed", "unknown role");
        if (!by.Scopes.Contains("workorder.write"))
        {
            Log($"{by.Id} was refused the {role} sign-off: missing workorder.write");
            return ("denied", $"{by.Name} ({by.Role}) may not sign off the release");
        }
        Signoffs.Add(role);
        Log($"{by.Id} signed off the release for {role}");
        return ("ok", $"{role} signed off");
    }
}
