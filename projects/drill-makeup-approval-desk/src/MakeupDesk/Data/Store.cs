using System.Data;
using System.Data.Common;
using System.Globalization;
using System.Reflection;
using Dapper;
using MakeupDesk.Domain;
using Microsoft.Data.SqlClient;
using Microsoft.Data.Sqlite;

namespace MakeupDesk.Data;

/// <summary>
/// Everything the desk knows lives here and nothing in the web process, so any number of web servers can share it.
/// Change() takes a lock in the database, reads the state after the lock is held and rolls back when the work throws.
/// </summary>
public abstract class Store
{
    static Store()
    {
        SqlMapper.AddTypeHandler(new DayHandler());
        SqlMapper.AddTypeHandler(new TimeHandler());
    }

    public abstract string Name { get; }
    protected abstract DbConnection Open();
    protected abstract DbTransaction Lock(DbConnection db);
    protected virtual DbTransaction BeginRead(DbConnection db) => db.BeginTransaction();
    protected abstract void CreateTables(DbConnection db);
    protected abstract void SaveRequest(DbConnection db, DbTransaction tx, Request changed, int expectedVersion);

    public State Load()
    {
        using var db = Open();
        using var tx = BeginRead(db);
        return Read(db, tx);
    }

    public IReadOnlyList<AuditLine> Audit()
    {
        using var db = Open();
        return db.Query<AuditRow>("SELECT Id, At, Who, What FROM AuditLine ORDER BY Id DESC").Take(40)
            .Select(a => new AuditLine(a.Id, DateTime.SpecifyKind(a.At, DateTimeKind.Utc), a.Who, a.What)).ToList();
    }

    public T Change<T>(Func<State, Writer, T> work)
    {
        try
        {
            using var db = Open();
            using var tx = Lock(db);
            var result = work(Read(db, tx), new Writer(this, db, tx));
            tx.Commit();
            return result;
        }
        catch (Exception e) when (IsBusy(e))
        {
            throw new DeskException(409, "busy", "Another decision is still being saved. Nothing was changed; try again.");
        }
    }

    public void Log(string who, string what) => Change((_, w) => { w.Log(who, what); return 0; });

    public void Prepare()
    {
        using (var db = Open()) CreateTables(db);
        Change((s, w) => { if (s.Members.Count == 0) w.Replace(Sample.State()); return 0; });
    }

    static bool IsBusy(Exception e) => e is SqliteException { SqliteErrorCode: 5 or 6 } or SqlException { Number: 50503 or 1205 or 1222 };

    static State Read(DbConnection db, DbTransaction tx)
    {
        var rules = db.Query<RulesRow>("SELECT WindowDays, HoursPerPeriod FROM UnitRules", transaction: tx).FirstOrDefault();
        return new(
            Sample.Today,
            rules is null ? Sample.Rules : new(rules.WindowDays, rules.HoursPerPeriod),
            db.Query<MemberRow>("SELECT Id, Name, Role, IdNumber FROM Member ORDER BY Id", transaction: tx)
                .Select(m => new Member(m.Id, m.Name, m.Role, m.IdNumber)).ToList(),
            db.Query<DutyRow>("SELECT MemberId, Day, Kind, Periods FROM Duty", transaction: tx)
                .Select(d => new Duty(d.MemberId, d.Day, d.Kind, d.Periods)).ToList(),
            db.Query<DayRow>("SELECT Day, Supervisor, Seats FROM MakeupDay ORDER BY Day", transaction: tx)
                .Select(d => new MakeupDay(d.Day, d.Supervisor, d.Seats)).ToList(),
            db.Query<RequestRow>("SELECT * FROM Request ORDER BY Id", transaction: tx)
                .Select(r => new Request(r.Id, r.MemberId, r.Missed, r.Periods, r.Excused, r.Reason, r.Day, r.Starts, r.Ends, r.Status, r.Version, r.DecidedBy, r.Note)).ToList());
    }

    protected static string Script(string file)
    {
        using var stream = Assembly.GetExecutingAssembly().GetManifestResourceStream($"MakeupDesk.Data.sql.{file}")!;
        return new StreamReader(stream).ReadToEnd();
    }

    public sealed class Writer(Store store, DbConnection db, DbTransaction tx)
    {
        void Run(string sql, object? values = null) => db.Execute(sql, values, tx);

        public void Save(Request changed, int expectedVersion) => store.SaveRequest(db, tx, changed, expectedVersion);

        public void Add(Member m) => Run("INSERT INTO Member (Id, Name, Role, IdNumber) VALUES (@Id, @Name, @Role, @IdNumber)", m);

        public void Add(Request r) => Run(
            """
            INSERT INTO Request (Id, MemberId, Missed, Periods, Excused, Reason, Day, Starts, Ends, Status, Version, DecidedBy, Note)
            VALUES (@Id, @MemberId, @Missed, @Periods, @Excused, @Reason, @Day, @Starts, @Ends, @Status, @Version, @DecidedBy, @Note)
            """, r);

        public void Put(MakeupDay d)
        {
            Run("DELETE FROM MakeupDay WHERE Day = @Day", d);
            Run("INSERT INTO MakeupDay (Day, Supervisor, Seats) VALUES (@Day, @Supervisor, @Seats)", d);
        }

        public void Put(UnitRules r)
        {
            Run("DELETE FROM UnitRules");
            Run("INSERT INTO UnitRules (WindowDays, HoursPerPeriod) VALUES (@WindowDays, @HoursPerPeriod)", r);
        }

        public void Log(string who, string what) => Run(
            "INSERT INTO AuditLine (At, Who, What) VALUES (@At, @Who, @What)",
            new { At = DateTime.UtcNow, Who = who, What = what.Length > 400 ? what[..400] : what });

        public void Replace(State s)
        {
            foreach (var table in new[] { "AuditLine", "Request", "Duty", "MakeupDay", "UnitRules", "Member" }) Run($"DELETE FROM {table}");
            foreach (var m in s.Members) Add(m);
            foreach (var d in s.Duties) Run("INSERT INTO Duty (MemberId, Day, Kind, Periods) VALUES (@MemberId, @Day, @Kind, @Periods)", d);
            foreach (var d in s.Days) Put(d);
            foreach (var r in s.Requests) Add(r);
            Put(s.Rules);
        }
    }

    sealed class MemberRow { public int Id { get; set; } public string Name { get; set; } = ""; public string Role { get; set; } = ""; public string IdNumber { get; set; } = ""; }
    sealed class DutyRow { public int MemberId { get; set; } public DateOnly Day { get; set; } public string Kind { get; set; } = ""; public int Periods { get; set; } }
    sealed class DayRow { public DateOnly Day { get; set; } public string Supervisor { get; set; } = ""; public int Seats { get; set; } }
    sealed class RulesRow { public int WindowDays { get; set; } public int HoursPerPeriod { get; set; } }
    sealed class AuditRow { public int Id { get; set; } public DateTime At { get; set; } public string Who { get; set; } = ""; public string What { get; set; } = ""; }
    sealed class RequestRow
    {
        public int Id { get; set; } public int MemberId { get; set; } public DateOnly Missed { get; set; } public int Periods { get; set; }
        public bool Excused { get; set; } public string Reason { get; set; } = ""; public DateOnly Day { get; set; }
        public TimeOnly Starts { get; set; } public TimeOnly Ends { get; set; } public string Status { get; set; } = "";
        public int Version { get; set; } public string? DecidedBy { get; set; } public string? Note { get; set; }
    }

    sealed class DayHandler : SqlMapper.TypeHandler<DateOnly>
    {
        public override DateOnly Parse(object value) =>
            value is DateTime d ? DateOnly.FromDateTime(d) : DateOnly.ParseExact((string)value, "yyyy-MM-dd", CultureInfo.InvariantCulture);

        public override void SetValue(IDbDataParameter p, DateOnly value)
        {
            if (p is SqlParameter) { p.DbType = DbType.Date; p.Value = value.ToDateTime(TimeOnly.MinValue); }
            else { p.DbType = DbType.String; p.Value = value.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture); }
        }
    }

    sealed class TimeHandler : SqlMapper.TypeHandler<TimeOnly>
    {
        public override TimeOnly Parse(object value) =>
            value is TimeSpan t ? TimeOnly.FromTimeSpan(t) : TimeOnly.ParseExact((string)value, "HH:mm", CultureInfo.InvariantCulture);

        public override void SetValue(IDbDataParameter p, TimeOnly value)
        {
            if (p is SqlParameter sql) { sql.SqlDbType = SqlDbType.Time; p.Value = value.ToTimeSpan(); }
            else { p.DbType = DbType.String; p.Value = value.ToString("HH:mm", CultureInfo.InvariantCulture); }
        }
    }
}

public sealed class SqlServerStore(string connectionString) : Store
{
    public override string Name => "SQL Server";

    protected override DbConnection Open()
    {
        var db = new SqlConnection(connectionString);
        db.Open();
        return db;
    }

    protected override DbTransaction Lock(DbConnection db)
    {
        var tx = db.BeginTransaction();
        db.Execute("dbo.usp_BeginDecision", transaction: tx, commandType: CommandType.StoredProcedure);
        return tx;
    }

    protected override void CreateTables(DbConnection db)
    {
        foreach (var batch in Script("sqlserver.sql").Split("\nGO\n")) db.Execute(batch);
    }

    protected override void SaveRequest(DbConnection db, DbTransaction tx, Request r, int expectedVersion)
    {
        try
        {
            db.Execute("dbo.usp_SaveRequest",
                new { r.Id, Version = expectedVersion, r.Status, r.Day, r.Starts, r.Ends, r.DecidedBy, r.Note },
                tx, commandType: CommandType.StoredProcedure);
        }
        catch (SqlException e) when (e.Number == 50409) { throw new DeskException(409, "stale", e.Message); }
        catch (SqlException e) when (e.Number == 50410) { throw new DeskException(409, "rule", e.Message); }
    }
}

public sealed class SqliteStore(string file) : Store
{
    public override string Name => "SQLite";
    public static string Address(string file) => $"Data Source={file};Default Timeout=5";

    protected override DbConnection Open()
    {
        var db = new SqliteConnection(Address(file));
        db.Open();
        return db;
    }

    // Deferred, so a reader sees one state and does not wait for the write lock.
    protected override DbTransaction BeginRead(DbConnection db) => ((SqliteConnection)db).BeginTransaction(deferred: true);

    // Not deferred, so this is BEGIN IMMEDIATE: the write lock is held before anything is read.
    protected override DbTransaction Lock(DbConnection db) => ((SqliteConnection)db).BeginTransaction(deferred: false);

    protected override void CreateTables(DbConnection db) => db.Execute("PRAGMA journal_mode = WAL;" + Script("sqlite.sql"));

    protected override void SaveRequest(DbConnection db, DbTransaction tx, Request r, int expectedVersion)
    {
        var rows = db.Execute(
            """
            UPDATE Request SET Status = @Status, Day = @Day, Starts = @Starts, Ends = @Ends,
                   DecidedBy = @DecidedBy, Note = @Note, Version = Version + 1
             WHERE Id = @Id AND Version = @Version
            """,
            new { r.Id, Version = expectedVersion, r.Status, r.Day, r.Starts, r.Ends, r.DecidedBy, r.Note }, tx);
        if (rows == 0) throw new DeskException(409, "stale", "The request changed since it was read.");
    }
}
