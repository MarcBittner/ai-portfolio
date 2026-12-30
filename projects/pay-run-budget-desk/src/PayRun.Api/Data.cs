namespace PayRun;

public record Client(int Id, string Name, int Employees, int FirstEmployee);

public static class Data
{
    public static readonly Client[] Clients =
    [
        new(1, "Small client", 200, 1),
        new(2, "Mid-size client", 4000, 201),
        new(3, "Large client", 40000, 4201),
    ];

    // Runs 1 to 9 are paid in 2025, runs 10 to 12 in 2026. Run 12 is the one about to close.
    public static string Build()
    {
        var path = Path.Combine(Path.GetTempPath(), $"payrun-{Guid.NewGuid():N}.db");
        using var db = new Db(path, readOnly: false);
        db.Exec("PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF");
        db.Exec("""
            CREATE TABLE paycheck(id INTEGER PRIMARY KEY, client_id INT, run_no INT, employee_id INT, pay_date TEXT, gross_cents INT, net_cents INT, note TEXT);
            CREATE TABLE nightly_total(client_id INTEGER PRIMARY KEY, gross_cents INT);
            BEGIN
            """);
        for (var run = 1; run <= 12; run++)
        {
            var date = run <= 9 ? $"2025-{run + 3:00}-28" : $"2026-{run - 9:00}-28";
            foreach (var c in Clients)
                db.Exec($"""
                    WITH RECURSIVE e(n) AS (SELECT {c.FirstEmployee} UNION ALL SELECT n + 1 FROM e WHERE n < {c.FirstEmployee + c.Employees - 1})
                    INSERT INTO paycheck(client_id, run_no, employee_id, pay_date, gross_cents, net_cents, note)
                    SELECT {c.Id}, {run}, n, '{date}', 200000 + n * 37 % 300000,
                           (200000 + n * 37 % 300000) * 72 / 100 * (CASE WHEN {run} = 12 AND n % 97 = 0 THEN 2 ELSE 1 END) + {run} * 13 % 70,
                           'regular pay, direct deposit' FROM e
                    """);
        }
        db.Exec("""
            INSERT INTO nightly_total SELECT client_id, SUM(gross_cents) FROM paycheck WHERE pay_date >= '2026-01-01' GROUP BY client_id;
            UPDATE paycheck SET gross_cents = gross_cents + 50000 WHERE run_no = 12 AND employee_id % 53 = 0;
            COMMIT;
            CREATE INDEX ix_client ON paycheck(client_id);
            CREATE INDEX ix_employee ON paycheck(employee_id, run_no);
            CREATE INDEX ix_run ON paycheck(client_id, run_no, employee_id, gross_cents, net_cents);
            CREATE INDEX ix_date ON paycheck(client_id, pay_date, gross_cents);
            ANALYZE
            """);
        return path;
    }
}
