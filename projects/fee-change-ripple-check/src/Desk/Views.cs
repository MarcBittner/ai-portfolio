using System.Globalization;
using FeeChange.Contracts;

namespace FeeChange.Desk;

public static class Views
{
    private static readonly CultureInfo Us = CultureInfo.InvariantCulture;

    public const string ByHand =
        "A finance clerk retypes the month's waived fees into a spreadsheet. A new reason code or a longer number needs a change there too.";

    public static string Day(DateOnly d) => d.ToString("ddd, MMM d, yyyy", Us);

    public static object Case(TestCase c, Change change) => new
    {
        c.No,
        c.Title,
        number = change.Key == "number" && c.OpenedAfter ? $"{c.Number} (10 digits) or {c.LongNumber} (12)" : c.Number,
        born = string.Join(" and ", c.Holders.Select(h => $"{h.Born.ToString("MMM d, yyyy", Us)}{(h.Student ? ", student" : "")}")),
        balance = c.BalanceCents >= FeeCalculator.Calculator.MinimumBalanceCents ? "above the minimum" : "below the minimum",
        feeDate = Day(c.FeeDate),
        expected = c.Expected switch
        {
            Waiver.Balance => "no fee: balance",
            Waiver.Youth => "no fee: youth",
            Waiver.Student when change.Key != "number" => "no fee: student",
            _ => "fee charged",
        } + (change.Key == "number" && c.OpenedAfter ? "; the account number arrives in full" : ""),
    };

    public static object Program(IBankProgram p, Impact impact) => new
    {
        p.Key,
        p.Name,
        p.Job,
        touched = impact.Touched.ContainsKey(p.Key),
        why = impact.Touched.GetValueOrDefault(p.Key) ?? [],
    };

    public static object Plan(PlanResult plan, DateOnly today) => new
    {
        today = Day(today),
        done = Day(plan.Done),
        effort = plan.Effort,
        steps = plan.Steps.Select(s => new { s.Title, s.Who, s.Days, s.How, start = Day(s.Start), end = Day(s.End) }),
    };

    public static object Audit(Proof proof, bool proven) => new
    {
        closed = proof.Closed && proven,
        released = proof.Rules.Count == 2,
        proof.Rules,
        proof.Checks,
        at = proof.At.ToString("MMM d, yyyy HH:mm:ss 'UTC'", Us),
        proof.Fingerprint,
    };
}
