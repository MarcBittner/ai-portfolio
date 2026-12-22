namespace ReleaseBoard;

public class Refused(int status, string message, IReadOnlyList<string>? blockers = null) : Exception(message)
{
    public int Status { get; } = status;
    public IReadOnlyList<string> Blockers { get; } = blockers ?? [];
}

/// <summary>Every change to a board, with the role allowed to make it. Any change clears a recorded decision.</summary>
public static class Actions
{
    public const string Manager = "manager", Qa = "qa", Developer = "developer";

    static void Require(string role, params string[] allowed)
    {
        if (!allowed.Contains(role))
            throw new Refused(403, $"{Title(role)} cannot do this. Switch Acting as to {string.Join(" or ", allowed.Select(Title))}.");
    }

    static string Title(string role) => role switch { Manager => "Senior manager", Qa => "QA lead", _ => "Developer" };

    static WorkItem Item(Board b, string id) =>
        b.Items.FirstOrDefault(i => i.Id == id) ?? throw new Refused(404, $"No item {id}");

    static Board Replace(Board b, WorkItem item) =>
        b with { Items = b.Items.Select(i => i.Id == item.Id ? item : i).ToList(), Decision = null };

    public static Board SetDays(Board b, string role, string developerId, int days)
    {
        Require(role, Manager);
        if (days is < 0 or > 60) throw new Refused(400, "Days must be between 0 and 60");
        if (b.Developers.All(d => d.Id != developerId)) throw new Refused(404, $"No developer {developerId}");
        return b with { Developers = b.Developers.Select(d => d.Id == developerId ? d with { Days = days } : d).ToList(), Decision = null };
    }

    public static Board SetRelease(Board b, string role, int? qaDays, string? rollbackPlan)
    {
        Require(role, Manager);
        if (qaDays is < 0 or > 200) throw new Refused(400, "QA days must be between 0 and 200");
        if (rollbackPlan?.Length > 300) throw new Refused(400, "Keep the rollback plan under 300 characters");
        return b with { QaDays = qaDays ?? b.QaDays, RollbackPlan = rollbackPlan?.Trim() ?? b.RollbackPlan, Decision = null };
    }

    public static Board SetReady(Board b, string role, string itemId, bool? criteriaAgreed, bool? vendorReady)
    {
        Require(role, Manager);
        var item = Item(b, itemId);
        return Replace(b, item with { CriteriaAgreed = criteriaAgreed ?? item.CriteriaAgreed, VendorReady = vendorReady ?? item.VendorReady });
    }

    public static Board Move(Board b, string role, string itemId, int step)
    {
        Require(role, Manager);
        var items = b.Items.ToList();
        var from = items.IndexOf(Item(b, itemId));
        var to = Math.Clamp(from + Math.Sign(step), 0, items.Count - 1);
        (items[from], items[to]) = (items[to], items[from]);
        return b with { Items = items, Decision = null };
    }

    public static Board Review(Board b, string role, string itemId)
    {
        Require(role, Developer, Manager);
        Committed(b, itemId);
        return Replace(b, Item(b, itemId) with { Reviewed = true });
    }

    public static Board Pass(Board b, string role, string itemId)
    {
        Require(role, Qa);
        Committed(b, itemId);
        var item = Item(b, itemId);
        if (!item.Reviewed) throw new Refused(409, $"{itemId} needs a code review before QA can pass it");
        var open = b.Defects.Where(d => d.ItemId == itemId && d.Blocking).Select(d => d.Id).ToList();
        if (open.Count > 0) throw new Refused(409, $"{itemId} has an open blocking defect: {string.Join(", ", open)}");
        return Replace(b, item with { Tested = true });
    }

    public static Board Fix(Board b, string role, string defectId)
    {
        Require(role, Developer);
        if (b.Defects.All(d => d.Id != defectId)) throw new Refused(404, $"No defect {defectId}");
        return b with { Defects = b.Defects.Select(d => d.Id == defectId ? d with { Open = false } : d).ToList(), Decision = null };
    }

    public static Board Decide(Board b, string role, string call, string? note, DateTimeOffset now)
    {
        Require(role, Manager);
        if (call is not ("go" or "no-go")) throw new Refused(400, "Call must be go or no-go");
        if (note?.Length > 300) throw new Refused(400, "Keep the note under 300 characters");
        var blockers = Planner.Check(b, Planner.Plan(b)).Blockers;
        if (call == "go" && blockers.Count > 0) throw new Refused(409, "Go refused: the release is not ready", blockers);
        return b with { Decision = new Decision(call, note?.Trim() ?? "", now) };
    }

    static void Committed(Board b, string itemId)
    {
        Item(b, itemId);
        if (!Planner.Plan(b).Any(r => r.ItemId == itemId && r.Committed))
            throw new Refused(409, $"{itemId} is not in this release");
    }
}
