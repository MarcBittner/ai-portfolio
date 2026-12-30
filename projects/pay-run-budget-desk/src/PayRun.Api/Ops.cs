using System.Collections.Concurrent;
using System.Diagnostics;

namespace PayRun;

public record Fix(string Id, string Label, string Detail);
public record Op(string Id, string Title, string Story, long Budget, int MaxQueries, Fix[] Fixes);
public record Measured(string Client, int Employees, long Work, int Queries, double Ms, string Answer, bool SameAnswer);
public record Trace(List<Measured> Clients, string[] Sql, List<string> Plan);
public record Row(string Client, int Employees, long Work, int Queries, double Ms, string Answer, bool SameAnswer, string[] Broken);
public record Report(bool Passed, long Budget, int MaxQueries, List<Row> Rows, string[] Sql, List<string> Plan);

public sealed class Ops(string path)
{
    public const long MinBudget = 1_000, MaxBudget = 100_000_000;

    public static readonly Op[] All =
    [
        new("register", "Pay register, last page", "The last 50 lines of the register for the run that is about to close.", 20_000, 1,
        [
            new("index", "Add a covering index", "Index on (client, run, employee) that also holds the amounts."),
            new("keyset", "Page by key, not by OFFSET", "Start after the last employee already shown instead of counting past every earlier line."),
        ]),
        new("precheck", "Check before the run closes", "Find every paycheck whose net pay moved more than 40% since the last run.", 1_500_000, 1,
        [
            new("setbased", "One set query", "Join the two runs once instead of asking the database about each employee."),
            new("index", "Add a covering index", "Index on (client, run, employee) that also holds the amounts."),
        ]),
        new("ytd", "Year-to-date gross", "The total each client's dashboard shows for this year. A correction to the latest run was posted this afternoon.", 900_000, 1,
        [
            new("range", "Search by date range", "Compare the date column itself instead of cutting the year out of each value."),
            new("index", "Add a covering index", "Index on (client, pay date) that also holds gross pay."),
            new("nightly", "Read last night's totals", "Return the total a nightly job stored."),
        ]),
    ];

    private readonly ConcurrentDictionary<string, Lazy<Trace>> cache = new();

    public static string? Validate(string? op, string? fixes, string? budget, out Op found, out string[] chosen, out long limit)
    {
        found = All.FirstOrDefault(o => o.Id == op)!;
        chosen = [];
        limit = 0;
        if (found is null) return "op: must be one of " + string.Join(", ", All.Select(o => o.Id));
        var known = found.Fixes.Select(f => f.Id).ToArray();
        var asked = (fixes ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries);
        if (asked.Except(known).Any()) return "fixes: must be from " + string.Join(", ", known);
        chosen = known.Where(asked.Contains).ToArray();
        if (string.IsNullOrEmpty(budget)) limit = found.Budget;
        else if (!long.TryParse(budget, out limit) || limit < MinBudget || limit > MaxBudget)
            return "budget: must be a whole number from 1,000 to 100,000,000";
        return null;
    }

    public Report Run(Op op, string[] fixes, long budget)
    {
        var t = Traced(op, fixes);
        var rows = t.Clients.Select(m => new Row(m.Client, m.Employees, m.Work, m.Queries, m.Ms, m.Answer, m.SameAnswer,
            new[]
            {
                m.SameAnswer ? null : "wrong answer",
                m.Work > budget ? "over the work budget" : null,
                m.Queries > op.MaxQueries ? "too many queries" : null,
            }.OfType<string>().ToArray())).ToList();
        return new Report(rows.All(r => r.Broken.Length == 0), budget, op.MaxQueries, rows, t.Sql, t.Plan);
    }

    // Fifteen combinations at most, so each is measured once and visitors cannot queue work.
    private Trace Traced(Op op, string[] fixes) =>
        cache.GetOrAdd($"{op.Id}:{string.Join(',', fixes)}", _ => new Lazy<Trace>(() =>
        {
            var before = fixes.Length == 0 ? null : Traced(op, []);
            using var db = new Db(path, readOnly: true);
            var clients = new List<Measured>();
            string[] sql = [];
            List<string> plan = [];
            foreach (var c in Data.Clients)
            {
                var clock = Stopwatch.StartNew();
                var r = Execute(db, op.Id, fixes, c);
                var ms = Math.Round(clock.Elapsed.TotalMilliseconds, 1);
                var same = before is null || before.Clients[c.Id - 1].Answer == r.Answer;
                clients.Add(new Measured(c.Name, c.Employees, r.Work, r.Queries, ms, r.Answer, same));
                sql = r.Sql.Select(q => q.Sql).ToArray();
                plan = r.Sql.SelectMany(q => db.Plan(q.Sql, q.Args)).ToList();
            }
            return new Trace(clients, sql, plan);
        })).Value;

    private record Executed(long Work, int Queries, string Answer, (string Sql, long[] Args)[] Sql);

    private static Executed Execute(Db db, string op, string[] fixes, Client c) => op switch
    {
        "register" => Register(db, fixes, c),
        "precheck" => Precheck(db, fixes, c),
        _ => YearToDate(db, fixes, c),
    };

    private static Executed Register(Db db, string[] fixes, Client c)
    {
        var index = fixes.Contains("index") ? "ix_run" : "ix_client";
        var keyset = fixes.Contains("keyset");
        var skip = c.Employees - 50;
        var sql = $"""
            SELECT employee_id, gross_cents, net_cents
            FROM paycheck INDEXED BY {index}
            WHERE client_id = ?1 AND run_no = 12{(keyset ? " AND employee_id > ?2" : "")}
            ORDER BY employee_id
            LIMIT 50{(keyset ? "" : " OFFSET ?2")}
            """;
        long[] args = [c.Id, keyset ? c.FirstEmployee + skip - 1 : skip];
        var r = db.Query(sql, args);
        var total = r.Rows.Sum(x => long.Parse(x[1]));
        return new(r.Work, 1, $"{r.Rows.Count} lines, employees {r.Rows[0][0]} to {r.Rows[^1][0]}, gross {Money(total)}", [(sql, args)]);
    }

    private static Executed Precheck(Db db, string[] fixes, Client c)
    {
        var indexed = fixes.Contains("index");
        var run = indexed ? "ix_run" : "ix_client";
        if (fixes.Contains("setbased"))
        {
            var sql = $"""
                SELECT c.employee_id
                FROM paycheck c INDEXED BY {run}
                JOIN paycheck p INDEXED BY {(indexed ? "ix_run" : "ix_employee")}
                  ON {(indexed ? "p.client_id = c.client_id AND " : "")}p.run_no = 11 AND p.employee_id = c.employee_id
                WHERE c.client_id = ?1 AND c.run_no = 12
                  AND abs(c.net_cents - p.net_cents) * 100 > p.net_cents * 40
                ORDER BY c.employee_id
                """;
            long[] args = [c.Id];
            var r = db.Query(sql, args);
            return new(r.Work, 1, Flagged(r.Rows.Select(x => x[0])), [(sql, args)]);
        }
        var list = $"SELECT employee_id, net_cents FROM paycheck INDEXED BY {run}\nWHERE client_id = ?1 AND run_no = 12 ORDER BY employee_id";
        var one = "-- sent once for every employee in the list\nSELECT net_cents FROM paycheck INDEXED BY ix_employee\nWHERE employee_id = ?1 AND run_no = 11";
        var current = db.Query(list, c.Id);
        var work = current.Work;
        var flagged = new List<string>();
        using var previous = db.Prepare(one);
        foreach (var row in current.Rows)
        {
            var p = db.Query(previous, long.Parse(row[0]));
            work += p.Work;
            long now = long.Parse(row[1]), then = long.Parse(p.Rows[0][0]);
            if (Math.Abs(now - then) * 100 > then * 40) flagged.Add(row[0]);
        }
        return new(work, current.Rows.Count + 1, Flagged(flagged), [(list, [c.Id]), (one, [c.FirstEmployee])]);
    }

    private static Executed YearToDate(Db db, string[] fixes, Client c)
    {
        var sql = fixes.Contains("nightly")
            ? "SELECT gross_cents FROM nightly_total WHERE client_id = ?1"
            : $"""
              SELECT SUM(gross_cents)
              FROM paycheck INDEXED BY {(fixes.Contains("index") ? "ix_date" : "ix_client")}
              WHERE client_id = ?1 AND {(fixes.Contains("range") ? "pay_date >= '2026-01-01' AND pay_date < '2027-01-01'" : "substr(pay_date, 1, 4) = '2026'")}
              """;
        long[] args = [c.Id];
        var r = db.Query(sql, args);
        return new(r.Work, 1, "gross " + Money(long.Parse(r.Rows[0][0])), [(sql, args)]);
    }

    private static string Flagged(IEnumerable<string> ids)
    {
        var all = ids.ToList();
        return $"{all.Count} paychecks flagged" + (all.Count > 0 ? $", first {all[0]}, last {all[^1]}" : "");
    }

    private static string Money(long cents) => "$" + (cents / 100m).ToString("N2", System.Globalization.CultureInfo.InvariantCulture);
}
