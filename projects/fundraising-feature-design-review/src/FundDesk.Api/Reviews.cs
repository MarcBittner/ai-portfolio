using System.Text.RegularExpressions;

namespace FundDesk.Api;

public record Finding(string Id, string Severity, string Where, string Comment, string Why);
public record DocReview(int Round, bool Approved, List<Finding> Open, List<string> Resolved);
public record CodeNote(int Line, string Severity, string Comment, string Why, string Try);

public static class Reviews
{
    public const string DocV1 = """
# Recurring gifts

## Problem
Donors can only give once. We lose supporters who would give monthly.

## Goals
Let a donor set up a monthly gift and change or stop it.

## Design
A nightly job reads the schedule table and charges every donor whose date is today, then writes a gift row.

## Data model
schedule(donor_id, amount, day_of_month, active)
""";

    public const string DocV2 = """
# Recurring gifts

## Problem
Donors can only give once. We lose supporters who would give monthly.

## Goals
Let a donor set up a monthly gift and change or stop it. Non-goal: changing past gifts.

## Design
A nightly job reads the schedule table, charges each donor due today, and writes a gift row. The charge request carries a key made from donor id and due date.

## Data model
schedule(donor_id, amount_cents, day_of_month, active). Amounts are whole cents, never floating point.

## Failure modes
If the job crashes half way, rerunning it is safe: the key makes a repeated charge return the first gift. A declined card is retried 3 times over 7 days, then the donor is told by email and the schedule pauses.

## Security and privacy
Card data stays with the payment provider; we keep only a token. Reads of a donor's schedule require that donor's session or a staff role, and every change is audit-logged.

## Rollout
Behind a flag for 5 percent of organizations, then 25, then all. Roll back by turning the flag off; scheduled rows are kept.

## Alternatives considered
Charging from the provider's own subscription feature: rejected because organizations need to report on one gift table.
""";

    private static readonly (string Section, string Severity, string Comment, string Why, string[] Needs)[] Rules =
    [
        ("Goals", "minor", "State a non-goal so the review knows where the scope stops.", "Reviewers can only say 'this is too big' if the edge is written down.", ["non-goal"]),
        ("Data model", "major", "Amounts must be whole cents, and the doc should say so.", "Floating point drifts: 10 monthly gifts of $0.10 do not add to $1.00.", ["cents"]),
        ("Design", "major", "Say how a repeated charge is recognised (a key per donor and due date).", "A crashed and rerun nightly job otherwise charges donors twice.", ["key"]),
        ("Failure modes", "blocker", "Add a Failure modes section: crash, rerun and declined card.", "Money features fail partway; the design has to say what happens then.", ["failure modes", "retried"]),
        ("Security and privacy", "blocker", "Add a Security and privacy section: card data, who can read a schedule, audit log.", "Donor data is the product's most sensitive asset.", ["security and privacy", "audit"]),
        ("Rollout", "major", "Add a Rollout section with a way back.", "A reviewer needs to know a bad release can be switched off.", ["rollout", "roll back"]),
        ("Alternatives considered", "minor", "Name at least one alternative and why it lost.", "It shows the choice was made, not defaulted into.", ["alternatives considered"]),
    ];

    public static DocReview ReviewDoc(string doc, int round, IEnumerable<string>? previouslyOpen)
    {
        var low = doc.ToLowerInvariant();
        var open = Rules.Where(r => !r.Needs.All(n => low.Contains(n)))
            .Select(r => new Finding($"{r.Section}", r.Severity, r.Section, r.Comment, r.Why)).ToList();
        var prev = previouslyOpen?.ToHashSet() ?? [];
        var resolved = prev.Where(p => open.All(o => o.Id != p)).ToList();
        return new DocReview(round, open.Count == 0, open, resolved);
    }

    public const string CodeSample = """
public decimal Donate(string donor, double amount)
{
    var sql = "INSERT INTO gift(donor, amount) VALUES('" + donor + "', " + amount + ")";
    db.Execute(sql);
    db.Execute("UPDATE totals SET sum = sum + " + amount);
    return amount;
}
""";

    private static readonly (Regex Pattern, string Severity, string Comment, string Why, string Try)[] CodeRules =
    [
        (new Regex(@"\bdouble\b|\bfloat\b"), "major", "Money is held in a floating-point type.", "0.1 + 0.2 is not 0.3, so totals drift and reports stop matching the bank.", "Use decimal, or whole cents in a long."),
        (new Regex(@"""\s*\+\s*\w+|\w+\s*\+\s*"""), "blocker", "SQL is built by joining strings.", "A donor named O'Brien breaks it; a crafted name rewrites it.", "Use parameters: VALUES(@donor, @cents)."),
        (new Regex(@"(?is)^(?!.*(transaction|BEGIN)).*UPDATE\s+totals"), "major", "The gift row and the running total are written separately.", "If the second write fails, the page shows a total that is not the sum of the gifts.", "Wrap both in one transaction, or compute the total from gifts."),
        (new Regex(@"(?is)^(?!.*(key|idempot)).*INSERT INTO gift"), "major", "Nothing recognises a repeated submit.", "A double click or a retry after a timeout records the gift twice.", "Take a submission key, with a unique index, and return the first gift on a repeat."),
    ];

    public static List<CodeNote> ReviewCode(string code)
    {
        var lines = code.Split('\n');
        var notes = new List<CodeNote>();
        foreach (var (pattern, sev, comment, why, tryThis) in CodeRules)
        {
            if (!pattern.IsMatch(code)) continue;
            var at = Array.FindIndex(lines, l => pattern.IsMatch(l));
            notes.Add(new CodeNote(at < 0 ? 1 : at + 1, sev, comment, why, tryThis));
        }
        return notes.OrderBy(n => n.Line).ToList();
    }
}
