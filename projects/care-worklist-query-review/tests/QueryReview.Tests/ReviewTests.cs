using QueryReview.Clinic;

namespace QueryReview.Tests;

public class CompareTests
{
    static readonly Dictionary<int, List<Fact>> Facts = new()
    {
        [1] = [new("M", "Active"), new("P", "a")], [2] = [new("M", "Active"), new("P", "b")],
        [3] = [new("M", "Paused"), new("P", "a")], [4] = [new("M", "Paused"), new("P", "b")], [5] = [new("M", "Paused"), new("P", "c")],
        [6] = [new("M", "Active"), new("P", "c")], [7] = [new("M", "Active"), new("P", "c")], [8] = [new("M", "Active"), new("P", "d")],
    };

    [Fact]
    public void The_facts_lost_rows_share_and_kept_rows_lack_are_the_reason()
    {
        // Lost: 3 to 8. Kept: 1 and 2, so "Active", "a" and "b" explain nothing. "Paused" has 3 rows, "c" has 3, "d" only one.
        var (groups, rest) = Compare.Explain([3, 4, 5, 6, 7, 8], [1, 2], k => Facts[k]);
        Assert.Equal(["M: Paused", "P: c"], groups.Select(g => g.Fact.Id));
        Assert.Equal([5, 6, 7], groups[1].Keys);
        Assert.Equal([8], rest);
    }

    [Fact]
    public void Nothing_shared_is_said_and_not_guessed()
    {
        var (groups, rest) = Compare.Explain([3], [4], k => Facts[k]);
        Assert.Empty(groups);
        Assert.Equal([3], rest);
    }
}

public class ReviewTests(ReviewTests.Shared shared) : IClassFixture<ReviewTests.Shared>
{
    public sealed class Shared : IDisposable
    {
        public readonly Reviewer Reviewer = new();
        public void Dispose() => Reviewer.Dispose();
    }

    readonly Reviewer _r = shared.Reviewer;

    Task<Verdict> Try(string task, int attempt, List<Kept>? kept = null, List<string>? intended = null) =>
        _r.Review(new(task, null, CareTasks.Find(task).Attempts[attempt].Code, kept, intended), default);

    Task<Verdict> Run(string task, string code, string? today = null) => _r.Review(new(task, today, code, null, null), default);

    /// <summary>The rule itself, worked out from the invented people without EF Core.</summary>
    static List<LabOrder> Waiting() => [.. Seed.Patients().SelectMany(p => p.LabOrders).Where(o => o.Results.Any(r => r.ReviewedOn is null))];

    [Fact]
    public async Task The_first_attempt_loses_patients_and_both_reasons_are_found()
    {
        var waiting = Waiting();
        var notActive = waiting.Where(o => o.Patient.Membership!.Status != "Active").ToList();
        var old = waiting.Where(o => o.Results.Max(r => r.ResultedOn) < Seed.Today.AddDays(-30)).ToList();
        var v = await Try("results", 0);
        Assert.Equal("Stop", v.Word);
        Assert.Equal(waiting.Count, v.Before!.Rows);
        // The figures the README names.
        Assert.Equal((78, 220, 612, 1), (v.Lost, v.Before.Rows, v.Before.Trips, v.After!.Trips));
        Assert.Equal(notActive.Union(old).Count(), v.Lost);
        Assert.Equal(0, v.Added + v.Different + v.Unexplained);
        Assert.Equal(["Membership: Ended", "Membership: Paused", "Waiting: more than 30 days"], v.Groups.Select(g => g.Fact).Order());
        Assert.Equal(old.Count, v.Groups.Single(g => g.Fact.StartsWith("Waiting")).Matches);
    }

    [Fact]
    public async Task A_kept_test_stops_the_second_attempt_and_lets_the_third_through()
    {
        var first = await Try("results", 0);
        var kept = first.Groups.Select(g => new Kept(g.Example, g.Fact, true)).ToList();
        Assert.All((await Try("results", 0, kept)).Tests, t => Assert.False(t.Passed));
        var second = await Try("results", 1, kept);
        Assert.Equal("Stop", second.Word);
        Assert.Equal(["Waiting: more than 30 days"], second.Tests.Where(t => !t.Passed).Select(t => t.Fact));
        var third = await Try("results", 2, kept);
        Assert.Equal("Can merge", third.Word);
        Assert.All(third.Tests, t => Assert.True(t.Passed));
        Assert.Equal((1, 1), (third.After!.Trips, third.After.TripsOnHalf));
        Assert.Equal("", third.Brief);
    }

    [Fact]
    public async Task The_same_list_with_a_query_per_row_goes_back()
    {
        var v = await Try("refills", 0);
        var active = Seed.Patients().SelectMany(p => p.Prescriptions).Count(p => p.Status == "Active" && p.RefillsLeft > 0);
        Assert.Equal("Send back", v.Word);
        Assert.Equal(0, v.Lost + v.Added + v.Different);
        Assert.Equal((1, active + 1), (v.Before!.Trips, v.After!.Trips));
        Assert.Equal(575, v.After.Trips);
        Assert.Equal("Can merge", (await Try("refills", 1)).Word);
    }

    [Fact]
    public async Task A_clean_change_can_merge_and_shows_sql_server_text()
    {
        var v = await Try("visits", 0);
        Assert.Equal("Can merge", v.Word);
        Assert.Contains("[Patients]", Assert.Single(v.After!.SqlServer));
    }

    [Fact]
    public async Task An_effect_somebody_wanted_does_not_stop_the_change()
    {
        var v = await Try("results", 0, null, ["lost Membership: Paused", "lost Membership: Ended"]);
        Assert.Equal("Stop", v.Word);
        var all = await Try("results", 0, null, ["lost Membership: Paused", "lost Membership: Ended", "lost Waiting: more than 30 days"]);
        Assert.Equal("Can merge", all.Word);
    }

    [Fact]
    public async Task Other_values_new_rows_double_rows_and_another_order_are_seen()
    {
        var good = CareTasks.Find("results").Attempts[2].Code;
        var values = await Run("results", good.Replace("r.Value > r.High || r.Value < r.Low", "r.Value > r.High"));
        Assert.True(values.Different > 0 && values.Word == "Stop" && values.Examples.All(e => e.Column == "OutOfRange"));
        var more = await Run("results", good.Replace(".Where(o => o.Results.Any(r => r.ReviewedOn == null))", ""));
        Assert.True(more.Added > 0);
        Assert.Equal("Already reviewed: yes", Assert.Single(more.Groups).Fact);
        var order = await Run("results", good.Replace("OrderBy(o => o.Id)", "OrderByDescending(o => o.Id)"));
        Assert.Equal("Send back", order.Word);
        var twice = await Run("results", good.Replace(".Select(o => new", ".SelectMany(o => o.Results, (o, r) => o).Select(o => new"));
        Assert.Contains(twice.Findings, f => f.Text.Contains("more than once"));
    }

    [Fact]
    public async Task Code_that_fails_is_a_verdict_and_a_wrong_method_of_today_is_an_input_error()
    {
        var v = await Run("results", "return await db.LabOrders.Select(o => new ReviewRow(o.Id, 0, o.Nothing, today, false)).ToListAsync();");
        Assert.Equal("Cannot run", v.Word);
        Assert.Contains("Line 1", v.Headline);
        Assert.Equal("Cannot run", (await Run("results", "return null;")).Word);
        await Assert.ThrowsAsync<NotAllowed>(() => Run("results", "return new List<ReviewRow>();", "nonsense"));
    }

    [Fact]
    public async Task An_empty_list_is_not_a_clean_change()
    {
        var v = await Run("results", "return new List<ReviewRow>();");
        Assert.Equal(("Stop", v.Before!.Rows), (v.Word, v.Lost));
    }

    [Fact]
    public async Task The_brief_for_the_agent_holds_no_patient()
    {
        var names = Seed.Patients().Select(p => p.Name).Distinct();
        var brief = (await Try("results", 0)).Brief;
        Assert.Contains("Membership: Paused", brief);
        Assert.DoesNotContain(names, brief.Contains);
    }
}
