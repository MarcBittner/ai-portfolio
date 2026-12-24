using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Data.Sqlite;

namespace StatementDesk;

public class Refused(int status, string message, IReadOnlyList<string>? reasons = null) : Exception(message)
{
    public int Status { get; } = status;
    public IReadOnlyList<string> Reasons { get; } = reasons ?? [];
}

public record StepState(string Step, string Name, string State, string? Voucher, string? Note);
public record Change(string At, string Cause, string Fix, string Detail, int Sales);

/// <summary>The day, its fixes and the progress of each statement. One writer at a time.</summary>
public class Desk
{
    public static readonly (string Id, string Name)[] Steps =
    [
        ("stock", "Release stock"), ("invoice", "Invoice sales"), ("payments", "Post payments"),
        ("drawer", "Post drawer difference"), ("close", "Close statement"),
    ];

    readonly string source;
    readonly object gate = new();
    public HeadOffice Ledger { get; }

    public Desk(string folder)
    {
        if (Directory.Exists(folder)) Directory.Delete(folder, true);
        Directory.CreateDirectory(folder);
        source = new SqliteConnectionStringBuilder { DataSource = Path.Combine(folder, "desk.db") }.ToString();
        Ledger = new HeadOffice(Path.Combine(folder, "head-office.db"));
        Reset();
    }

    SqliteConnection Open()
    {
        var c = new SqliteConnection(source);
        c.Open();
        return c;
    }

    public static string StatementId(string store) => $"{store}-{Sample.DayCode}";

    public void Reset()
    {
        lock (gate)
        {
            Ledger.Reset();
            using var c = Open();
            using var tx = c.BeginTransaction();
            c.Run("""
                DROP TABLE IF EXISTS doc; DROP TABLE IF EXISTS step; DROP TABLE IF EXISTS statement; DROP TABLE IF EXISTS change;
                CREATE TABLE doc(kind TEXT NOT NULL, id TEXT NOT NULL, body TEXT NOT NULL, PRIMARY KEY(kind,id)) WITHOUT ROWID;
                CREATE TABLE statement(store TEXT PRIMARY KEY, state TEXT NOT NULL CHECK(state IN('open','stopped','posted')));
                CREATE TABLE step(store TEXT NOT NULL REFERENCES statement(store), step TEXT NOT NULL, state TEXT NOT NULL,
                  voucher TEXT, note TEXT, PRIMARY KEY(store,step));
                CREATE TABLE change(no INTEGER PRIMARY KEY, at TEXT NOT NULL, cause TEXT NOT NULL, fix TEXT NOT NULL, detail TEXT NOT NULL, sales INTEGER NOT NULL);
                """);
            var w = Sample.Create();
            Save(c, new World(), w);
            foreach (var s in w.Stores.Keys) c.Run("INSERT INTO statement VALUES($1,'open')", s);
            tx.Commit();
        }
    }

    static void Save(SqliteConnection c, World before, World after)
    {
        void Table<T>(string kind, Dictionary<string, T> old, Dictionary<string, T> now) where T : class
        {
            foreach (var (id, value) in now)
                if (!ReferenceEquals(old.GetValueOrDefault(id), value))
                    c.Run("INSERT INTO doc VALUES($1,$2,$3) ON CONFLICT(kind,id) DO UPDATE SET body=excluded.body", kind, id, JsonSerializer.Serialize(value));
            foreach (var id in old.Keys.Where(id => !now.ContainsKey(id)))
                c.Run("DELETE FROM doc WHERE kind=$1 AND id=$2", kind, id);
        }
        Table("store", before.Stores, after.Stores);
        Table("item", before.Items, after.Items);
        Table("txn", before.Txns, after.Txns);
        Table("shift", before.Shifts, after.Shifts);
        Table("stock", before.Stocks, after.Stocks);
        Table("settlement", before.Settlements, after.Settlements);
        Table("journal", before.Journals, after.Journals);
        Table("offline", before.Offline, after.Offline);
    }

    static World Load(SqliteConnection c)
    {
        Dictionary<string, T> Table<T>(string kind) =>
            c.Rows("SELECT id, body FROM doc WHERE kind=$1", r => (r.GetString(0), JsonSerializer.Deserialize<T>(r.GetString(1))!), kind)
                .ToDictionary(x => x.Item1, x => x.Item2);
        return new()
        {
            Stores = Table<Store>("store"), Items = Table<Item>("item"), Txns = Table<Txn>("txn"), Shifts = Table<Shift>("shift"),
            Stocks = Table<Stock>("stock"), Settlements = Table<Settlement>("settlement"), Journals = Table<Journal>("journal"), Offline = Table<Txn>("offline"),
        };
    }

    public (World World, Dictionary<string, string> States, List<Change> Changes) Read()
    {
        lock (gate)
        {
            using var c = Open();
            return (Load(c), c.Rows("SELECT store, state FROM statement", r => (r.GetString(0), r.GetString(1))).ToDictionary(x => x.Item1, x => x.Item2),
                c.Rows("SELECT at, cause, fix, detail, sales FROM change ORDER BY no DESC", r => new Change(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetInt32(4))));
        }
    }

    /// <summary>Changes when anything the reader decided on has changed.</summary>
    public static string Fingerprint(World w, Cause cause)
    {
        var text = JsonSerializer.Serialize(new { cause.Id, cause.Issues, Fixes = cause.Fixes.Select(f => f.Id), Sales = cause.Issues.Select(i => i.Txn is null ? null : w.Txns[i.Txn]) });
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(text)))[..16];
    }

    public IReadOnlyList<string> Apply(string causeId, string fixId, string fingerprint)
    {
        lock (gate)
        {
            using var c = Open();
            var w = Load(c);
            var causes = Diagnosis.Causes(w);
            var cause = causes.FirstOrDefault(x => x.Id == causeId)
                ?? throw new Refused(409, "This cause is no longer open. Someone else may have fixed it.");
            var fix = cause.Fixes.FirstOrDefault(f => f.Id == fixId) ?? throw new Refused(404, "This cause has no such fix.");
            if (Fingerprint(w, cause) != fingerprint)
                throw new Refused(409, "The sales behind this cause changed after you opened it. Look again before you decide.");
            var verdict = Diagnosis.Judge(w, causes, cause, fix);
            if (!verdict.Accepted) throw new Refused(422, "This fix is refused.", verdict.Reasons);

            var after = w.Copy();
            fix.Apply(after);
            using var tx = c.BeginTransaction();
            Save(c, w, after);
            c.Run("INSERT INTO change(at,cause,fix,detail,sales) VALUES($1,$2,$3,$4,$5)", DateTime.UtcNow.ToString("HH:mm:ss"),
                cause.Title, fix.Title, fix.Detail, after.Txns.Values.Count(t => !ReferenceEquals(w.Txns.GetValueOrDefault(t.Id), t)));
            tx.Commit();
            return verdict.Frees;
        }
    }

    /// <summary>Everything about one statement at one moment. A reset replaces both databases, so it must not run in between.</summary>
    public (World World, string State, List<StepState> Steps, List<Voucher> Vouchers) Statement(string store)
    {
        lock (gate)
        {
            var (w, states, _) = Read();
            if (!states.TryGetValue(store, out var state)) throw new Refused(404, "No such store.");
            using var c = Open();
            return (w, state, StepsOf(c, store), Ledger.Vouchers(StatementId(store)));
        }
    }

    static List<StepState> StepsOf(SqliteConnection c, string store)
    {
        var done = c.Rows("SELECT step, state, voucher, note FROM step WHERE store=$1",
            r => (Id: r.GetString(0), State: r.GetString(1), Voucher: r.IsDBNull(2) ? null : r.GetString(2), Note: r.IsDBNull(3) ? null : r.GetString(3)), store)
            .ToDictionary(x => x.Id);
        return Steps.Select(s => done.TryGetValue(s.Id, out var d) ? new StepState(s.Id, s.Name, d.State, d.Voucher, d.Note) : new(s.Id, s.Name, "waiting", null, null)).ToList();
    }

    /// <summary>Runs the steps that are not done yet. A step counts as done only after head office has answered.</summary>
    public void Post(string store, string fault)
    {
        lock (gate)
        {
            using var c = Open();
            var state = c.Rows("SELECT state FROM statement WHERE store=$1", r => r.GetString(0), store).SingleOrDefault()
                ?? throw new Refused(404, "No such store.");
            if (state == "posted") throw new Refused(409, $"Statement {StatementId(store)} is already posted.");
            var w = Load(c);
            if (!Rules.Ready(w, store))
                throw new Refused(409, $"Statement {StatementId(store)} is held.", Diagnosis.Causes(w).Where(x => x.Stores.Contains(store)).Select(x => x.Title).ToList());

            void Mark(string step, string result, string? voucher, string? note) => c.Run(
                "INSERT INTO step VALUES($1,$2,$3,$4,$5) ON CONFLICT(store,step) DO UPDATE SET state=excluded.state, voucher=excluded.voucher, note=excluded.note",
                store, step, result, voucher, note);
            foreach (var step in StepsOf(c, store).Where(s => s.State != "done"))
            {
                // From here on head office may hold part of this statement, even if this process dies.
                c.Run("UPDATE statement SET state='stopped' WHERE store=$1", store);
                var entries = Entries(w, store, step.Step);
                if (entries.Count == 0)
                {
                    Mark(step.Step, "done", null, step.Step == "close" ? $"{w.Live(store).Count()} sales closed" : "Nothing to post");
                    continue;
                }
                try
                {
                    var r = Ledger.Post($"{StatementId(store)}:{step.Step}", StatementId(store), step.Step, w.Stores[store].Currency, entries, fault);
                    Mark(step.Step, "done", r.Number, r.AlreadyThere ? "Head office already had this voucher. Taken over, not posted again" : null);
                }
                catch (ReplyLost e)
                {
                    Mark(step.Step, "unknown", null, $"{e.Message}. It may or may not be posted");
                    throw new Refused(424, $"Statement {StatementId(store)} stopped at \"{step.Name}\". {e.Message}.");
                }
            }
            c.Run("UPDATE statement SET state='posted' WHERE store=$1", store);
        }
    }

    public static List<Entry> Entries(World w, string store, string step)
    {
        var s = w.Stores[store];
        var sales = w.Live(store).ToList();
        var lines = sales.SelectMany(t => t.Lines).ToList();
        var list = new List<Entry>();
        void Book(string account, decimal amount) // positive is a debit
        {
            if (amount != 0) list.Add(new(account, Math.Max(amount, 0), Math.Max(-amount, 0)));
        }
        decimal Net(bool service) => lines.Where(l => (w.Items[l.Item].Service) == service).Sum(l => l.Amount - (s.PricesIncludeTax ? l.Tax : 0));
        switch (step)
        {
            case "stock":
                var cost = s.Round(lines.Sum(l => l.Qty * w.Items[l.Item].CostUsd) / s.UsdRate);
                Book("5000 Cost of goods sold", cost);
                Book("1300 Store inventory", -cost);
                break;
            case "invoice":
                Book("1100 Store receivable", sales.Sum(t => t.Total));
                Book("4000 Merchandise sales", -Net(false));
                Book("4100 Service sales", -Net(true));
                Book("2200 Sales tax payable", -lines.Sum(l => l.Tax));
                break;
            case "payments":
                Book("1010 Card clearing", sales.Sum(t => t.Of("card")));
                Book("1000 Store cash", sales.Sum(t => t.Of("cash")));
                Book("6900 Cash rounding", sales.Sum(t => t.Total - t.Paid));
                Book("1100 Store receivable", -sales.Sum(t => t.Total));
                break;
            case "drawer":
                var over = w.Shifts.Values.Where(x => x.Store == store).Sum(x => x.CashCounted) - sales.Sum(t => t.Of("cash"));
                Book("1000 Store cash", over);
                Book("6910 Cash over and short", -over);
                break;
        }
        return list;
    }
}
