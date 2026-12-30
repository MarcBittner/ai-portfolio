using PayRun;
using Xunit;
using Xunit.Abstractions;

public class Shared : IDisposable
{
    private readonly string path = Data.Build();
    public Ops Ops { get; }
    public Shared() => Ops = new Ops(path);
    public void Dispose() => File.Delete(path);
}

public class Tests(Shared shared, ITestOutputHelper output) : IClassFixture<Shared>
{
    private Report Run(string op, string fixes, string? budget = null)
    {
        Assert.Null(Ops.Validate(op, fixes, budget, out var found, out var chosen, out var limit));
        var r = shared.Ops.Run(found, chosen, limit);
        foreach (var row in r.Rows)
            output.WriteLine($"{op} [{fixes}] {row.Employees}: work {row.Work} queries {row.Queries} ms {row.Ms} {row.Answer} {string.Join('/', row.Broken)}");
        return r;
    }

    [Theory]
    [InlineData("register", "", "index", "keyset")]
    [InlineData("precheck", "", "setbased", "index")]
    [InlineData("ytd", "", "range", "index")]
    public void Only_both_fixes_keep_the_large_client_inside_the_budget(string op, string none, string first, string second)
    {
        var bare = Run(op, none);
        Assert.Empty(bare.Rows[0].Broken.Except(["too many queries"]));
        Assert.Contains("over the work budget", bare.Rows[2].Broken);
        Assert.False(Run(op, first).Passed);
        Assert.False(Run(op, second).Passed);
        var both = Run(op, $"{first},{second}");
        Assert.True(both.Passed);
        Assert.Equal(bare.Rows.Select(r => r.Answer), both.Rows.Select(r => r.Answer));
    }

    [Fact]
    public void Asking_once_per_employee_is_refused_for_the_query_count()
    {
        var r = Run("precheck", "index", "100000000");
        Assert.Equal(40001, r.Rows[2].Queries);
        Assert.Equal(["too many queries"], r.Rows[2].Broken);
    }

    [Fact]
    public void Stored_totals_are_cheap_and_refused_because_they_miss_a_correction()
    {
        var r = Run("ytd", "nightly");
        Assert.All(r.Rows, row => Assert.Equal(["wrong answer"], row.Broken));
    }

    [Theory]
    [InlineData("nothing", "", "", "op:")]
    [InlineData("register", "range", "", "fixes:")]
    [InlineData("register", "", "12.5", "budget:")]
    [InlineData("register", "", "999", "budget:")]
    public void Wrong_input_names_the_field(string op, string fixes, string budget, string field) =>
        Assert.StartsWith(field, Ops.Validate(op, fixes, budget, out _, out _, out _));
}
