using Microsoft.Data.SqlClient;

namespace HandoffDesk.Api;

public sealed class SqlStore(string connectionString) : IStore
{
    public async Task Migrate()
    {
        using var stream = typeof(SqlStore).Assembly.GetManifestResourceStream("HandoffDesk.Api.Sql.schema.sql")!;
        var script = await new StreamReader(stream).ReadToEndAsync();
        await using var c = await Open();
        foreach (var batch in script.Split("\nGO", StringSplitOptions.RemoveEmptyEntries))
            await Command(c, batch).ExecuteNonQueryAsync();
    }

    public async Task Reset()
    {
        var (students, done, failures) = Catalog.Seed();
        await using var c = await Open();
        await Command(c, "DELETE dbo.handoff_log; DELETE dbo.handoff_failures; DELETE dbo.handoff_steps; DELETE dbo.students; DELETE dbo.fixes; DELETE dbo.decisions;").ExecuteNonQueryAsync();
        foreach (var s in students)
            await Command(c, "INSERT dbo.students VALUES (@a, @b, @c)", s.Id, s.Name, s.Program).ExecuteNonQueryAsync();
        foreach (var (id, step) in done)
            await Command(c, "INSERT dbo.handoff_steps (student_id, step) VALUES (@a, @b)", id, step).ExecuteNonQueryAsync();
        foreach (var f in failures)
            await Command(c, "INSERT dbo.handoff_failures VALUES (@a, @b, @c)", f.StudentId, f.Cause, f.Attempts).ExecuteNonQueryAsync();
        foreach (var (id, line) in Catalog.SeedLog())
            await Command(c, "INSERT dbo.handoff_log (student_id, line) VALUES (@a, @b)", id, line).ExecuteNonQueryAsync();
    }

    public async Task<State> Load()
    {
        await using var c = await Open();
        var students = await Rows(c, "SELECT id, name, program FROM dbo.students ORDER BY id", r => new Student(r.GetString(0), r.GetString(1), r.GetString(2)));
        var done = await Rows(c, "SELECT student_id, step FROM dbo.handoff_steps", r => (r.GetString(0), (int)r.GetByte(1)));
        var failures = await Rows(c, "SELECT student_id, cause, attempts FROM dbo.handoff_failures ORDER BY student_id", r => new Failure(r.GetString(0), r.GetString(1), r.GetInt32(2)));
        var fixes = await Rows(c, "SELECT cause FROM dbo.fixes", r => r.GetString(0));
        var decision = await Rows(c, "SELECT option_code, reason FROM dbo.decisions", r => new Decision(r.GetString(0), r.GetString(1)));
        return new State(students, done.ToHashSet(), failures, fixes.ToHashSet(), decision.FirstOrDefault());
    }

    public async Task<IReadOnlyList<string>> Log(string studentId)
    {
        await using var c = await Open();
        return await Rows(c, "SELECT line FROM dbo.handoff_log WHERE student_id = @a ORDER BY id", r => r.GetString(0), studentId);
    }

    public async Task<bool> CompleteStep(string studentId, int step, string line)
    {
        await using var c = await Open();
        return (bool)(await Command(c, "EXEC dbo.usp_complete_step @a, @b, @c", studentId, step, line).ExecuteScalarAsync())!;
    }

    public Task RecordAttempt(string studentId, string line) =>
        Run("UPDATE dbo.handoff_failures SET attempts = attempts + 1 WHERE student_id = @a; INSERT dbo.handoff_log (student_id, line) VALUES (@a, @b)", studentId, line);

    public Task ClearFailure(string studentId) => Run("DELETE dbo.handoff_failures WHERE student_id = @a", studentId);

    public Task ApplyFix(string cause) => Run("IF NOT EXISTS (SELECT 1 FROM dbo.fixes WHERE cause = @a) INSERT dbo.fixes VALUES (@a)", cause);

    public Task Append(string studentId, string line) => Run("INSERT dbo.handoff_log (student_id, line) VALUES (@a, @b)", studentId, line);

    public Task Decide(Decision d) => Run("DELETE dbo.decisions; INSERT dbo.decisions VALUES (1, @a, @b)", d.Option, d.Reason);

    async Task Run(string sql, params object[] args)
    {
        await using var c = await Open();
        await Command(c, sql, args).ExecuteNonQueryAsync();
    }

    async Task<SqlConnection> Open()
    {
        var c = new SqlConnection(connectionString);
        await c.OpenAsync();
        return c;
    }

    static SqlCommand Command(SqlConnection c, string sql, params object[] args)
    {
        var cmd = new SqlCommand(sql, c);
        for (var i = 0; i < args.Length; i++) cmd.Parameters.AddWithValue("@" + (char)('a' + i), args[i]);
        return cmd;
    }

    static async Task<List<T>> Rows<T>(SqlConnection c, string sql, Func<SqlDataReader, T> map, params object[] args)
    {
        var list = new List<T>();
        await using var r = await Command(c, sql, args).ExecuteReaderAsync();
        while (await r.ReadAsync()) list.Add(map(r));
        return list;
    }
}
