namespace SiteDesk;

public sealed class CycleException(string[] ids) : Exception("dependency cycle: " + string.Join(" -> ", ids))
{
    public string[] Ids { get; } = ids;
}

public static class Scheduler
{
    // Kahn's algorithm, O(V+E). Ready work orders are taken in (priority, due) order.
    public static List<WorkOrder> Order(IEnumerable<WorkOrder> orders)
    {
        var list = orders.ToList();
        var ids = list.Select(o => o.Id).ToHashSet();
        var indeg = list.ToDictionary(o => o.Id, o => o.DependsOn.Count(ids.Contains));
        var next = new Dictionary<string, List<WorkOrder>>();
        foreach (var o in list)
            foreach (var d in o.DependsOn.Where(ids.Contains))
                (next.TryGetValue(d, out var l) ? l : next[d] = new()).Add(o);

        var ready = new PriorityQueue<WorkOrder, (int, DateTime, string)>();
        foreach (var o in list.Where(o => indeg[o.Id] == 0)) ready.Enqueue(o, (o.Priority, o.DueLocal, o.Id));

        var result = new List<WorkOrder>();
        while (ready.TryDequeue(out var cur, out _))
        {
            result.Add(cur);
            if (!next.TryGetValue(cur.Id, out var children)) continue;
            foreach (var c in children)
                if (--indeg[c.Id] == 0) ready.Enqueue(c, (c.Priority, c.DueLocal, c.Id));
        }
        if (result.Count != list.Count)
            throw new CycleException(list.Where(o => indeg[o.Id] > 0).Select(o => o.Id).ToArray());
        return result;
    }
}
