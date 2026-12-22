using Microsoft.Data.SqlClient;

namespace ReleaseBoard;

/// <summary>SQL Server store. Queries carry no team filter: row-level security applies it from SESSION_CONTEXT.</summary>
public class SqlStore : IBoardStore
{
    readonly string connectionString;

    public SqlStore(string connectionString)
    {
        this.connectionString = connectionString;
        using var stream = typeof(SqlStore).Assembly.GetManifestResourceStream("ReleaseBoard.Api.Db.schema.sql")!;
        var script = new StreamReader(stream).ReadToEnd();
        using var c = new SqlConnection(connectionString);
        c.Open();
        foreach (var batch in script.ReplaceLineEndings("\n").Split("\nGO\n", StringSplitOptions.RemoveEmptyEntries))
            Run(c, null, batch);
    }

    public string Kind => "sqlserver";

    public SqlConnection Open(string team)
    {
        var c = new SqlConnection(connectionString);
        c.Open();
        Run(c, null, "EXEC sp_set_session_context N'team', @p0", team);
        return c;
    }

    public Board Get(string team) => Change(team, b => b, save: false);

    public Board Update(string team, Func<Board, Board> change) => Change(team, change, save: true);

    public Board Reset(string team) => Change(team, _ => Seed.For(team), save: true);

    Board Change(string team, Func<Board, Board> change, bool save)
    {
        using var c = Open(team);
        using var tx = c.BeginTransaction();
        Run(c, tx, "EXEC sp_getapplock @Resource = @p0, @LockMode = 'Exclusive'", "rb:" + team);
        var current = Read(c, tx, team);
        if (current is null)
        {
            current = Seed.For(team);
            Write(c, tx, current);
        }
        var next = change(current);
        if (save) Write(c, tx, next);
        tx.Commit();
        return next;
    }

    static SqlCommand Command(SqlConnection c, SqlTransaction? tx, string sql, object?[] args)
    {
        var cmd = new SqlCommand(sql, c, tx);
        for (var i = 0; i < args.Length; i++) cmd.Parameters.AddWithValue($"@p{i}", args[i] ?? DBNull.Value);
        return cmd;
    }

    static void Run(SqlConnection c, SqlTransaction? tx, string sql, params object?[] args)
    {
        using var cmd = Command(c, tx, sql, args);
        cmd.ExecuteNonQuery();
    }

    static List<T> Query<T>(SqlConnection c, SqlTransaction tx, string sql, Func<SqlDataReader, T> map)
    {
        using var cmd = Command(c, tx, sql, []);
        using var r = cmd.ExecuteReader();
        var rows = new List<T>();
        while (r.Read()) rows.Add(map(r));
        return rows;
    }

    static Board? Read(SqlConnection c, SqlTransaction tx, string team)
    {
        var release = Query(c, tx,
            "SELECT name, ship_date, qa_days, rollback_plan, decision_call, decision_note, decided_at FROM rb.releases",
            r => new Board(team, r.GetString(0), r.GetString(1), r.GetInt32(2), r.GetString(3), [], [], [], [],
                r.IsDBNull(4) ? null : new Decision(r.GetString(4), r.GetString(5), r.GetDateTimeOffset(6)))).FirstOrDefault();
        if (release is null) return null;

        return release with
        {
            Developers = Query(c, tx, "SELECT id, name, skills, days FROM rb.developers ORDER BY seq",
                r => new Developer(r.GetString(0), r.GetString(1), r.GetString(2).Split(','), r.GetInt32(3))),
            Items = Query(c, tx,
                "SELECT id, title, kind, area, skill, dev_days, qa_days, criteria_agreed, depends_on, vendor, vendor_ready, reviewed, tested FROM rb.work_items ORDER BY priority",
                r => new WorkItem(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4), r.GetInt32(5), r.GetInt32(6),
                    r.GetBoolean(7), r.IsDBNull(8) ? null : r.GetString(8), r.IsDBNull(9) ? null : r.GetString(9),
                    r.GetBoolean(10), r.GetBoolean(11), r.GetBoolean(12))),
            Defects = Query(c, tx, "SELECT id, item_id, title, severity, is_open FROM rb.defects ORDER BY id",
                r => new Defect(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetBoolean(4))),
            Areas = Query(c, tx, "SELECT name, known_by FROM rb.areas ORDER BY name",
                r => new Area(r.GetString(0), r.GetString(1).Split(','))),
        };
    }

    static void Write(SqlConnection c, SqlTransaction tx, Board b)
    {
        Run(c, tx, "DELETE rb.defects; DELETE rb.work_items; DELETE rb.developers; DELETE rb.areas; DELETE rb.releases;");
        Run(c, tx, "INSERT rb.releases VALUES (@p0,@p1,@p2,@p3,@p4,@p5,@p6,@p7)",
            b.Team, b.Release, b.ShipDate, b.QaDays, b.RollbackPlan, b.Decision?.Call, b.Decision?.Note, b.Decision?.At);
        for (var i = 0; i < b.Developers.Count; i++)
        {
            var d = b.Developers[i];
            Run(c, tx, "INSERT rb.developers VALUES (@p0,@p1,@p2,@p3,@p4,@p5)", b.Team, d.Id, i, d.Name, string.Join(',', d.Skills), d.Days);
        }
        for (var i = 0; i < b.Items.Count; i++)
        {
            var w = b.Items[i];
            Run(c, tx, "INSERT rb.work_items VALUES (@p0,@p1,@p2,@p3,@p4,@p5,@p6,@p7,@p8,@p9,@p10,@p11,@p12,@p13,@p14)",
                b.Team, w.Id, i, w.Title, w.Kind, w.Area, w.Skill, w.DevDays, w.QaDays, w.CriteriaAgreed, w.DependsOn, w.Vendor, w.VendorReady, w.Reviewed, w.Tested);
        }
        foreach (var d in b.Defects)
            Run(c, tx, "INSERT rb.defects VALUES (@p0,@p1,@p2,@p3,@p4,@p5)", b.Team, d.Id, d.ItemId, d.Title, d.Severity, d.Open);
        foreach (var a in b.Areas)
            Run(c, tx, "INSERT rb.areas VALUES (@p0,@p1,@p2)", b.Team, a.Name, string.Join(',', a.KnownBy));
    }
}
