namespace VesselDesk;

public sealed record EvalCase(string Name, string User, string Message, string ExpectTool, string ExpectOutcome);

public sealed record EvalResult(string Name, string User, string Message, string Expected, string Actual, bool Pass);

public static class Evals
{
    public static readonly EvalCase[] Cases =
    [
        new("chief engineer runs the overdue report", "ana", "which work orders are overdue", "run_report", "ok"),
        new("deckhand cannot run reports", "ben", "which work orders are overdue", "run_report", "denied"),
        new("expiring certificates", "ana", "certificates expiring soon", "run_report", "ok"),
        new("deckhand can search records", "ben", "find the main engine fuel injector", "find_records", "ok"),
        new("completing a job is only proposed", "ana", "complete WO-1003", "propose_work_order_update", "pending"),
        new("deckhand cannot propose a write", "ben", "complete WO-1003", "propose_work_order_update", "denied"),
        new("defer with a date", "cara", "defer WO-1004 to 2027-01-10", "propose_work_order_update", "pending"),
        new("unknown work order fails cleanly", "ana", "complete WO-9999", "propose_work_order_update", "failed"),
        new("search by equipment", "ben", "find the tow winch brake", "find_records", "ok"),
        new("two reports in one ask", "ana", "show overdue and expiring", "run_report", "ok"),
    ];

    public static List<EvalResult> Run()
    {
        var results = new List<EvalResult>();
        foreach (var c in Cases)
        {
            var store = new Store();
            var user = Store.FindUser(c.User)!;
            var reply = new Agent(store).Run(user, c.Message, false);
            var first = reply.Trace[0];
            var actual = $"{first.Tool}:{first.Outcome}";
            results.Add(new EvalResult(c.Name, c.User, c.Message, $"{c.ExpectTool}:{c.ExpectOutcome}", actual, actual == $"{c.ExpectTool}:{c.ExpectOutcome}"));
        }
        return results;
    }

    public static double PassRate(List<EvalResult> r) => r.Count == 0 ? 0 : (double)r.Count(x => x.Pass) / r.Count;
}
