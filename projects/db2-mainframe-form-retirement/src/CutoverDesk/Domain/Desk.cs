using System.Globalization;
using Microsoft.Data.Sqlite;

namespace CutoverDesk.Domain;

public sealed record Difference(string Number, string Field, string Db2, string Sql, string Cause);
public sealed record Reconciliation(int Db2Count, int SqlCount, long Db2Cents, long SqlCents, List<Difference> Differences);
public sealed record Query(string Name, string Db2);
public sealed record Replay(Voucher Keyed, string Mainframe, string? Web, bool Matches);
public sealed record AuditEntry(string When, string User, string Action);

public sealed class VoucherInput
{
    public string? Vendor { get; set; }
    public string? Tin { get; set; }
    public string? Amount { get; set; }
    public string? ServiceDate { get; set; }
    public string? Fund { get; set; }
}

public sealed class Desk
{
    public static readonly string[] Users = ["R. Ames (clerk)", "D. Okafor (supervisor)"];
    public static readonly string[] Funds = ["0100", "0420", "0731"];
    public const string Db2Connection = "Database=APVOUCH;Server=db2prod.agency.example:50000;UID=apbatch;PWD=not-a-real-password;";

    public static readonly Query[] Queries =
    [
        new("Open vouchers list", "SELECT VOUCHER_NO, VENDOR_NAME || ' (' || FUND_CD || ')' AS VENDOR, AMOUNT\n  FROM VOUCHER\n WHERE PAID_DATE IS NULL\n ORDER BY AMOUNT DESC\n FETCH FIRST 20 ROWS ONLY\n  WITH UR;"),
        new("Days from service to payment", "SELECT VOUCHER_NO, DAYS(VALUE(PAID_DATE, CURRENT DATE)) - DAYS(SERVICE_DATE) AS AGE\n  FROM VOUCHER;"),
        new("Fund summary for the month-end report", "SELECT SUBSTR(FUND_CD, 1, 2) AS FUND_GROUP, SUM(AMOUNT) AS TOTAL, CURRENT TIMESTAMP AS RUN_AT\n  FROM VOUCHER\n GROUP BY SUBSTR(FUND_CD, 1, 2)\n OPTIMIZE FOR 10 ROWS;"),
    ];

    readonly object gate = new();
    readonly SqliteConnection db = new("Data Source=:memory:");
    public List<Voucher> Source { get; private set; } = [];
    public bool MappingFixed { get; private set; }

    public Desk()
    {
        db.Open();
        Reset();
    }

    public void Reset()
    {
        lock (gate)
        {
            Source = Seed().Select(v => FixedRecord.Read(FixedRecord.Write(v))).ToList();
            MappingFixed = false;
            Run("DROP TABLE IF EXISTS voucher; DROP TABLE IF EXISTS audit;");
            Run("CREATE TABLE voucher (number TEXT PRIMARY KEY, vendor TEXT NOT NULL, tin TEXT NOT NULL, cents INTEGER NOT NULL, service_date TEXT NOT NULL, paid_date TEXT, fund TEXT NOT NULL, status TEXT NOT NULL, entered_by TEXT)");
            Run("CREATE TABLE audit (id INTEGER PRIMARY KEY, at TEXT NOT NULL, user TEXT NOT NULL, action TEXT NOT NULL)");
            Load();
        }
    }

    public void Reload()
    {
        lock (gate)
        {
            MappingFixed = true;
            Run("DELETE FROM voucher WHERE entered_by IS NULL");
            Load();
            Log("migration", "Reloaded the DB2 unload with the corrected column mapping");
        }
    }

    /// <summary>The first load reproduces common conversion faults so the reconciliation has something real to find.</summary>
    void Load()
    {
        foreach (var v in Source)
        {
            if (!MappingFixed && v.Number == "V0000107") continue;
            var row = MappingFixed ? v : v with
            {
                Cents = Math.Abs(v.Cents),
                Fund = v.Number == "V0000104" ? v.Fund.TrimStart('0') : v.Fund,
                Vendor = v.Vendor.Replace('Ñ', '?'),
                PaidDate = v.PaidDate ?? new DateOnly(9999, 12, 31),
            };
            Insert(row, null);
        }
    }

    public List<Voucher> Migrated()
    {
        lock (gate)
        {
            using var cmd = db.CreateCommand();
            cmd.CommandText = "SELECT number, vendor, tin, cents, service_date, paid_date, fund, status FROM voucher ORDER BY number";
            using var r = cmd.ExecuteReader();
            var rows = new List<Voucher>();
            while (r.Read())
                rows.Add(new Voucher(r.GetString(0), r.GetString(1), r.GetString(2), r.GetInt64(3), Date(r.GetString(4)),
                    r.IsDBNull(5) ? null : Date(r.GetString(5)), r.GetString(6), r.GetString(7)));
            return rows;
        }
    }

    public Reconciliation Reconcile()
    {
        var numbers = Source.Select(v => v.Number).ToHashSet();
        var sql = Migrated().Where(v => numbers.Contains(v.Number)).ToDictionary(v => v.Number);
        var found = new List<Difference>();
        foreach (var s in Source)
        {
            if (!sql.TryGetValue(s.Number, out var t))
            {
                found.Add(new(s.Number, "whole row", "present", "missing", "Row rejected by the load"));
                continue;
            }
            void Check(string field, string a, string b, string cause)
            {
                if (a != b) found.Add(new(s.Number, field, a, b, cause));
            }
            Check("amount", s.Amount, t.Amount, "Sign character lost: a credit became a charge");
            Check("fund", s.Fund, t.Fund, "Fund code loaded as a number, leading zero lost");
            Check("vendor", s.Vendor, t.Vendor, "Wrong code page for the EBCDIC extract");
            Check("paid date", s.PaidDate?.ToString("yyyy-MM-dd") ?? "not paid", t.PaidDate?.ToString("yyyy-MM-dd") ?? "not paid", "DB2 placeholder date 9999-12-31 loaded as a real date");
        }
        return new(Source.Count, sql.Count, Source.Sum(v => v.Cents), sql.Values.Sum(v => v.Cents), found);
    }

    /// <summary>Validates one entry with the old program's edits. Returns the voucher, or the errors.</summary>
    public (Voucher? Voucher, List<string> Errors) Validate(VoucherInput input, string number, DateOnly today)
    {
        var errors = new List<string>();
        var vendor = (input.Vendor ?? "").Trim().ToUpperInvariant();
        var tin = (input.Tin ?? "").Replace("-", "").Trim();
        if (vendor.Length is 0 or > 30) errors.Add("Vendor name is required, 30 characters at most.");
        if (tin.Length != 9 || !tin.All(char.IsAsciiDigit)) errors.Add("Tax ID must be 9 digits.");
        if (!decimal.TryParse(input.Amount, NumberStyles.Number, CultureInfo.InvariantCulture, out var amount)
            || amount == 0 || Math.Abs(amount) > 999_999_999.99m || amount * 100 != decimal.Truncate(amount * 100))
            errors.Add("Amount must be a non-zero dollar figure with at most 2 decimals. Use a minus sign for a credit.");
        if (!DateOnly.TryParseExact(input.ServiceDate, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var service)
            || service > today)
            errors.Add("Service date is required and cannot be in the future.");
        if (!Funds.Contains(input.Fund)) errors.Add("Choose a fund code from the list.");
        if (errors.Count > 0) return (null, errors);
        return (new Voucher(number, vendor, tin, (long)(amount * 100), service, null, input.Fund!, "E"), errors);
    }

    public (Voucher? Voucher, List<string> Errors) Enter(VoucherInput input, string user)
    {
        lock (gate)
        {
            var all = Migrated();
            if (all.Count >= 200) return (null, ["The sample system is full. Press Reset sample data."]);
            var next = "V" + (all.Select(v => int.Parse(v.Number[1..], CultureInfo.InvariantCulture)).Append(200).Max() + 1).ToString("D7", CultureInfo.InvariantCulture);
            var (v, errors) = Validate(input, next, DateOnly.FromDateTime(DateTime.UtcNow));
            if (v is null) return (null, errors);
            if (all.Any(a => a.Tin == v.Tin && a.Cents == v.Cents && a.ServiceDate == v.ServiceDate))
                return (null, ["Duplicate: this tax ID already has a voucher for that amount and service date."]);
            Insert(v, user);
            Log(user, $"Entered {v.Number} for tax ID {v.MaskedTin}, amount {v.Amount}");
            return (v, errors);
        }
    }

    public string? Approve(string number, string user)
    {
        lock (gate)
        {
            using var cmd = db.CreateCommand();
            cmd.CommandText = "SELECT entered_by FROM voucher WHERE number = $n AND status = 'E' AND entered_by IS NOT NULL";
            cmd.Parameters.AddWithValue("$n", number);
            if (cmd.ExecuteScalar() is not string enteredBy) return "That voucher is not waiting for approval.";
            var refusal = user != Users[1] ? "Only a supervisor can approve."
                : enteredBy == user ? "The person who entered a voucher cannot approve it." : null;
            if (refusal is null) Run("UPDATE voucher SET status = 'A' WHERE number = $n", ("$n", number));
            Log(user, refusal is null ? $"Approved {number}" : $"Refused approval of {number}: {refusal}");
            return refusal;
        }
    }

    public List<(Voucher Voucher, string EnteredBy)> Entered()
    {
        var all = Migrated().ToDictionary(v => v.Number);
        lock (gate)
        {
            using var cmd = db.CreateCommand();
            cmd.CommandText = "SELECT number, entered_by FROM voucher WHERE entered_by IS NOT NULL ORDER BY number DESC";
            using var r = cmd.ExecuteReader();
            var rows = new List<(Voucher, string)>();
            while (r.Read()) rows.Add((all[r.GetString(0)], r.GetString(1)));
            return rows;
        }
    }

    /// <summary>Entries captured from the green screen, with the record the mainframe wrote for each.</summary>
    public List<Replay> ParallelRun()
    {
        (VoucherInput Keyed, string Number, string Mainframe)[] captured =
        [
            (new() { Vendor = "Cedar Lab Supply", Tin = "00-0481516", Amount = "1284.50", ServiceDate = "2026-11-03", Fund = "0100" }, "V0000150",
             "V0000150CEDAR LAB SUPPLY              000481516" + "0000012845{" + "2026-11-039999-12-310100E"),
            (new() { Vendor = "Peachtree Courier", Tin = "000023420", Amount = "-75.25", ServiceDate = "2026-11-09", Fund = "0420" }, "V0000151",
             "V0000151PEACHTREE COURIER             000023420" + "0000000752N" + "2026-11-099999-12-310420E"),
            (new() { Vendor = "Muñoz Medical Transport", Tin = "000108642", Amount = "319.07", ServiceDate = "2026-11-12", Fund = "0731" }, "V0000152",
             "V0000152MUÑOZ MEDICAL TRANSPORT       000108642" + "0000003190G" + "2026-11-129999-12-310731E"),
        ];
        return captured.Select(c =>
        {
            var (v, _) = Validate(c.Keyed, c.Number, new DateOnly(2026, 11, 30));
            var web = v is null ? null : FixedRecord.Write(v);
            return new Replay(v ?? FixedRecord.Read(c.Mainframe), c.Mainframe, web, web == c.Mainframe);
        }).ToList();
    }

    public List<AuditEntry> Audit()
    {
        lock (gate)
        {
            using var cmd = db.CreateCommand();
            cmd.CommandText = "SELECT at, user, action FROM audit ORDER BY id DESC LIMIT 50";
            using var r = cmd.ExecuteReader();
            var rows = new List<AuditEntry>();
            while (r.Read()) rows.Add(new(r.GetString(0), r.GetString(1), r.GetString(2)));
            return rows;
        }
    }

    public void Log(string user, string action)
    {
        lock (gate)
        {
            Run("INSERT INTO audit (at, user, action) VALUES ($a, $u, $x)",
                ("$a", DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss 'UTC'", CultureInfo.InvariantCulture)), ("$u", user), ("$x", action));
            Run("DELETE FROM audit WHERE id <= (SELECT MAX(id) FROM audit) - 500");
        }
    }

    void Insert(Voucher v, string? enteredBy) => Run(
        "INSERT INTO voucher VALUES ($n, $v, $t, $c, $s, $p, $f, $st, $e)",
        ("$n", v.Number), ("$v", v.Vendor), ("$t", v.Tin), ("$c", v.Cents), ("$s", v.ServiceDate.ToString("yyyy-MM-dd")),
        ("$p", v.PaidDate?.ToString("yyyy-MM-dd")), ("$f", v.Fund), ("$st", v.Status), ("$e", enteredBy));

    void Run(string sql, params (string Name, object? Value)[] args)
    {
        using var cmd = db.CreateCommand();
        cmd.CommandText = sql;
        foreach (var (name, value) in args) cmd.Parameters.AddWithValue(name, value ?? DBNull.Value);
        cmd.ExecuteNonQuery();
    }

    static DateOnly Date(string s) => DateOnly.ParseExact(s, "yyyy-MM-dd", CultureInfo.InvariantCulture);

    static IEnumerable<Voucher> Seed()
    {
        (string Vendor, long Cents, int Day, bool Paid, string Fund)[] rows =
        [
            ("CEDAR LAB SUPPLY", 248_000, 2, true, "0100"),
            ("PEACHTREE COURIER", 18_450, 3, true, "0420"),
            ("MUÑOZ MEDICAL TRANSPORT", 96_200, 5, false, "0731"),
            ("HARBOR RECORDS STORAGE", 410_075, 6, true, "0420"),
            ("CEDAR LAB SUPPLY", -32_500, 9, true, "0100"),
            ("LOWCOUNTRY IT SERVICES", 1_275_000, 10, false, "0100"),
            ("PIEDMONT VACCINE COLD CHAIN", 889_930, 12, false, "0731"),
            ("BLUE RIDGE INTERPRETERS", 64_000, 16, true, "0100"),
            ("PEACHTREE COURIER", -4_200, 18, true, "0420"),
            ("MIDLANDS OFFICE MACHINES", 152_340, 20, true, "0100"),
            ("HARBOR RECORDS STORAGE", 398_800, 23, false, "0420"),
            ("BLUE RIDGE INTERPRETERS", 72_500, 25, true, "0100"),
        ];
        return rows.Select((r, i) => new Voucher($"V{101 + i:D7}", r.Vendor, $"000{100_000 + i * 7_919:D6}", r.Cents,
            new DateOnly(2026, 10, r.Day), r.Paid ? new DateOnly(2026, 11, r.Day) : null, r.Fund, r.Paid ? "P" : "A"));
    }
}
