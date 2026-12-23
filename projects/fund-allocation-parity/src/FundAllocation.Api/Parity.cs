namespace FundAllocation;

public record Cause(string Id, string Title, string Desktop, string Service);

public record Difference(string CallId, string InvestorId, decimal Desktop, decimal Service, Dictionary<string, decimal> ByCause);

public record Decision(string Cause, bool Adopt, string Reason);

public record Gate(bool Open, string[] Blockers);

public static class Parity
{
    public static readonly Cause[] Causes =
    [
        new("excused", "Excused investors",
            "Leaves the excused investor's share uncalled, so the deal is short.",
            "Shares it among the investors who take part."),
        new("days", "Management fee period",
            "Charges a quarter of the annual fee every quarter.",
            "Charges actual days out of 365."),
        new("pennies", "Rounding",
            "Rounds each investor's line on its own, so the lines can miss the total by cents.",
            "Gives leftover cents to the largest remainders, so the lines add up exactly."),
    ];

    public static Rules Apply(IReadOnlyDictionary<string, Decision> decisions)
    {
        bool Adopted(string id) => !decisions.TryGetValue(id, out var d) || d.Adopt;
        return new(Adopted("excused"), Adopted("days"), Adopted("pennies"));
    }

    /// Switches one behaviour at a time, in a fixed order, so the causes add up to the whole difference to the cent.
    public static Difference[] Compare(FundData fund)
    {
        Rules[] steps =
        [
            Rules.Desktop,
            Rules.Desktop with { ReallocateExcused = true },
            new(true, true, false),
            Rules.Service,
        ];
        return fund.Calls.SelectMany(call =>
        {
            var runs = steps.Select(r => Engine.Calculate(fund, call, r)).ToArray();
            return fund.Investors.Select((inv, n) => new Difference(
                call.Id, inv.Id, runs[0].Lines[n].Total, runs[^1].Lines[n].Total,
                Causes.Select((c, s) => (c.Id, Delta: runs[s + 1].Lines[n].Total - runs[s].Lines[n].Total))
                    .Where(x => x.Delta != 0).ToDictionary(x => x.Id, x => x.Delta)));
        }).Where(d => d.ByCause.Count > 0).ToArray();
    }

    public static Gate Check(FundData fund, IReadOnlyDictionary<string, Decision> decisions)
    {
        var blockers = Causes.Where(c => !decisions.ContainsKey(c.Id))
            .Select(c => $"No decision recorded for: {c.Title}").ToList();
        var rules = Apply(decisions);
        foreach (var call in fund.Calls)
        {
            var run = Engine.Calculate(fund, call, rules);
            if (run.Shortfall != 0)
                blockers.Add($"{call.Name} does not reconcile: {Math.Abs(run.Shortfall):N2} {(run.Shortfall > 0 ? "short" : "over")}");
        }
        return new(blockers.Count == 0, [.. blockers]);
    }
}
