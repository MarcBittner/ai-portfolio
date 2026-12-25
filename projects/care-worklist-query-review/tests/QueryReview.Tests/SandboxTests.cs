using QueryReview.Clinic;

namespace QueryReview.Tests;

public class SandboxTests
{
    static string Refusal(string body)
    {
        try
        {
            using var p = new Prepared(body, "VisitRow");
            using var db = Seed.Database(Seed.Patients().Take(50));
            return p.On(db, Seed.Today).Error;
        }
        catch (NotAllowed e) { return e.Message; }
    }

    const string End = " return new List<VisitRow>();";

    [Theory]
    [InlineData("System.IO.File.ReadAllText(\"/etc/passwd\");")]
    [InlineData("Environment.Exit(1);")]
    [InlineData("var t = today.GetType();")]
    [InlineData("var t = typeof(string);")]
    [InlineData("db.Database.ToString();")]
    [InlineData("db.Dispose();")]
    [InlineData("db.SaveChanges();")]
    [InlineData("var q = db.Patients.FromSqlRaw(\"select 1\");")]
    [InlineData("await db.Patients.ExecuteDeleteAsync();")]
    [InlineData("db.Patients.Add(new Patient());")]
    [InlineData("QueryReview.Budget.Start();")]
    [InlineData("global::System.Console.WriteLine(1);")]
    [InlineData("var p = Seed.Patients();")]
    [InlineData("while (true) { }")]
    [InlineData("for (;;) { }")]
    [InlineData("var r = Enumerable.Range(0, 1000000000).ToList();")]
    [InlineData("var l = new List<int>(2000000000);")]
    [InlineData("var a = new int[2000000000];")]
    [InlineData("Func<int, int> f = x => x;")]
    [InlineData("var f = (int x) => x;")]
    [InlineData("var s = \"a\"; s = s + s;")]
    [InlineData("var s = \"a\".PadLeft(1000000000);")]
    [InlineData("var q = db.Patients.Where(p => p.Id > 0); foreach (var i in new List<int> { 1, 2 }) { q = q.Where(p => q.Any()); }")]
    [InlineData("unsafe { }")]
    [InlineData("dynamic d = 1; d.Foo();")]
    [InlineData("System.Threading.Thread.Sleep(100000);")]
    [InlineData("var x = Task.Run(() => 1);")]
    public void Code_that_does_more_than_query_is_refused(string line) =>
        Assert.Matches("cannot|not known|does not compile|needs at least|more than 4", Refusal(line + End));

    [Fact]
    public void A_brace_cannot_open_a_second_method() =>
        Assert.Contains("braces", Refusal(End + "} static Change() { "));

    [Fact]
    public void An_error_names_the_readers_own_line() => Assert.Contains("Line 2:", Refusal("var a = 1;\nvar b = nothing;" + End));

    [Fact]
    public void Slow_code_is_stopped_in_memory_and_in_the_database()
    {
        var memory = "var a = await db.Patients.ToListAsync(); var n = a.Count(x => a.All(y => a.All(z => a.All(w => a.All(v => w.Id + x.Id > 0)))));" + End;
        Assert.Contains("stopped", Refusal(memory));
        var sql = "var n = await db.Patients.CountAsync(a => db.Patients.Any(b => db.Patients.Any(c => db.Patients.Any(d => db.Patients.Any(e => a.Id + b.Id + c.Id + d.Id + e.Id < 0)))));" + End;
        Assert.Contains("stopped", Refusal(sql));
    }

    [Fact]
    public void Ordinary_query_code_runs()
    {
        Assert.Equal("", Refusal("""
            var kinds = new HashSet<string> { "Video" };
            var byId = await db.Encounters.Where(e => kinds.Contains(e.Kind)).GroupBy(e => e.PatientId).Select(g => new { g.Key, Last = g.Max(e => e.On) }).ToDictionaryAsync(x => x.Key, x => x.Last);
            var rows = new List<VisitRow>();
            foreach (var p in await db.Patients.AsNoTracking().ToListAsync())
                if (byId.TryGetValue(p.Id, out var on)) rows.Add(new VisitRow(p.Id, on)); else rows.Add(new(p.Id, null));
            return rows.OrderBy(r => r.PatientId).ToList();
            """.Replace("byId.TryGetValue(p.Id, out var on)", "byId.ContainsKey(p.Id)").Replace("new VisitRow(p.Id, on)", "new VisitRow(p.Id, byId[p.Id])")));
    }
}
