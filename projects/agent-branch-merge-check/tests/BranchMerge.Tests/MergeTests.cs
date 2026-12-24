using BranchMerge;

namespace BranchMerge.Tests;

/// <summary>Counts are worked out by hand from the values tried for the sample.</summary>
public class SampleTests
{
    // Tried: 3 memberships, 9 lab ages (89-91, 179-181, 364-366), 3 hematocrits (53.9, 54, 54.1), 3 stocks (6-8), 2 doses.
    // 3 x 9 x 3 x 3 x 2 = 486.
    static Task<Report> Check(string? merged = null, params (string Key, string Choice)[] choices) =>
        Checker.Check(Sample.Request with { Merged = merged, Choices = choices.ToDictionary(c => c.Key, c => c.Choice) }, default);

    const string Clash = "HoldForLab | ShipBridge | HoldForLab | BookVisit | ShipBridge";
    const string Surprise = "Ship | Ship | HoldForLab | Ship | ShipBridge";

    [Fact]
    public async Task All_tests_pass_and_the_merge_is_still_wrong()
    {
        Report r = await Check();
        Assert.Null(r.Problem);
        Assert.Equal(10, r.Tests.Count);
        Assert.All(r.Tests, t => Assert.True(t.Alone && t.Merged));
        Assert.Equal(("hold", 486, false), (r.Verdict, r.Cases, r.Sampled));
        // Not cancelled (2), hematocrit up to 54 (2), high dose, lab 91, 179 or 180 days old (3), 6 days left: 12.
        Finding f = r.Findings.Single(x => x.Kind == "surprise");
        Assert.Equal((Surprise, 12, "HoldForLab", "ShipBridge"), (f.Key, f.Count, f.Expected, f.Merged));
        Assert.Equal(("91", "6", "true"), (f.Example["DaysSinceLab"], f.Example["DaysLeft"], f.Example["HighDose"]));
        // Not cancelled (2), up to 54 (2), either dose (2), lab 366 days old, 6 days left: 8.
        f = r.Findings.Single(x => x.Kind == "clash");
        Assert.Equal((Clash, 8, null, "ShipBridge"), (f.Key, f.Count, f.Expected, f.Merged));
    }

    [Fact]
    public async Task Each_ticket_is_shown_with_the_decisions_it_changes()
    {
        Report r = await Check();
        Assert.Equal(
        [
            ("bridge-supply", "HoldForLab", "ShipBridge", 32),  // 4 lab ages over 180, 6 days left, 2 x 2 x 2
            ("high-dose-labs", "Ship", "HoldForLab", 36),       // 3 lab ages, 3 stocks, 2 x 2
            ("yearly-visit", "HoldForLab", "BookVisit", 24),    // 366 days, 3 stocks, 2 x 2 x 2
        ], r.Changes.Select(c => (c.Branch, c.From, c.To, c.Count)));
    }

    [Fact]
    public async Task Two_branches_can_go_in_now()
    {
        Report r = await Check();
        Assert.Equal(["surprise", "clash", "clean"], r.Pairs.Select(p => p.Status));
        Assert.Equal(["high-dose-labs", "yearly-visit"], r.MergeNow);
    }

    [Fact]
    public async Task A_person_settles_the_clash_and_the_repair_has_to_follow()
    {
        Report r = await Check(null, (Clash, "BookVisit"));
        Assert.All(r.Findings, f => Assert.True(f.Open));
        Assert.Contains("Decision.BookVisit", r.PinnedTests);
        string repaired = r.MergedText.Replace(Sample.Fault, Sample.Repairs[0]);
        Report after = await Check(repaired, (Clash, "BookVisit"));
        Assert.Equal(("ready", 3), (after.Verdict, after.MergeNow.Count));
        // Both findings stay on the list as settled, so their tests can still be copied.
        Assert.Equal([("HoldForLab", 12, false), ("BookVisit", 8, false)], after.Findings.Select(f => (f.Merged, f.Count, f.Open)));
        Assert.Equal(r.PinnedTests, after.PinnedTests);
        // The same file is wrong when the person chose the bridge.
        Assert.Equal("hold", (await Check(repaired, (Clash, "ShipBridge"))).Verdict);
    }

    [Fact]
    public async Task The_pinned_tests_fail_before_the_repair_and_pass_after_it()
    {
        Report r = await Check(null, (Clash, "BookVisit"));
        string repaired = r.MergedText.Replace(Sample.Fault, Sample.Repairs[0]);
        Compiled before = Compiler.Compile("m", r.MergedText, [("t", r.PinnedTests)], default);
        Compiled after = Compiler.Compile("m", repaired, [("t", r.PinnedTests)], default);
        JobResult run = await Runner.Run(new([before.Image, after.Image], "RefillPolicy.Decide", Cases.Inputs([("m", before)], "RefillPolicy.Decide"), [], [0, 1]), default);
        Assert.Equal(2, run.Tests[0].Count);
        Assert.All(run.Tests[0], t => Assert.NotNull(t.Failure));
        Assert.All(run.Tests[1], t => Assert.Null(t.Failure));
    }

    [Fact]
    public async Task Taking_the_merge_as_it_is_closes_a_finding()
    {
        Report r = await Check(null, (Clash, "ShipBridge"), (Surprise, "ShipBridge"));
        Assert.Equal("ready", r.Verdict);
        Assert.All(r.Findings, f => Assert.False(f.Open));
    }

    [Fact]
    public async Task A_repair_that_breaks_a_ticket_is_not_ready()
    {
        Report r = await Check((await Check()).MergedText.Replace(Sample.Fault, "false"), (Clash, "BookVisit"));
        Assert.Equal("hold", r.Verdict);
        Assert.Contains(r.Tests, t => t is { Alone: true, Merged: false, Name: "Late_lab_and_few_days_left_ships_a_bridge" });
    }
}

public class TextMergeTests
{
    [Theory]
    [InlineData("a\nb\nc\n", "A\nb\nc\n", "a\nb\nC\n", "A\nb\nC\n", 0)]
    [InlineData("a\nb\nc\n", "a\nX\nc\n", "a\nY\nc\n", "a\nX\nc\n", 1)]
    [InlineData("a\nb\nc\n", "a\nX\nc\n", "a\nX\nc\n", "a\nX\nc\n", 0)]
    [InlineData("a\nb\nc\n", "A\nb\nc\n", "a\nB\nc\n", "A\nb\nc\n", 1)] // touching changes, as in git
    [InlineData("a\nb\nc\n", "a\nc\n", "a\nb\nc\nd\n", "a\nc\nd\n", 0)]
    public void Merges_by_line(string start, string ours, string theirs, string want, int conflicts)
    {
        MergeResult r = TextMerge.Merge(start, ours, theirs);
        Assert.Equal((want, conflicts), (r.Text, r.Conflicts.Count));
    }
}

public class OwnCodeTests
{
    const string Base = "public static class P { public static string F(int age) { return age > 17 ? \"yes\" : \"no\"; } }\n";

    static Task<Report> Check(string a, string b, string start = Base) =>
        Checker.Check(new(start, [new("one", "", a, ""), new("two", "", b, "")]), default);

    [Fact]
    public async Task Plain_values_work_without_a_record()
    {
        Report r = await Check(Base.Replace("17", "20"), Base);
        // 16, 17, 18, 19, 20 and 21 are tried; 18, 19 and 20 change.
        Assert.Equal(("ready", 6, 3), (r.Verdict, r.Cases, r.Changes.Single().Count));
    }

    [Fact]
    public async Task A_text_conflict_is_shown_and_not_guessed()
    {
        Report r = await Check(Base.Replace("17", "20"), Base.Replace("17", "21"));
        Assert.Equal(("conflict", 1), (r.Verdict, r.Conflicts.Count));
        Assert.Equal("text", r.Pairs.Single().Status);
    }

    [Theory]
    [InlineData("return System.IO.File.ReadAllText(\"/etc/passwd\");", "not allowed")]
    [InlineData("return System.Environment.MachineName;", "not allowed")]
    [InlineData("return \"\".GetType().Assembly.Location;", "not allowed")]
    [InlineData("return typeof(string).Name;", "not allowed")]
    [InlineData("return DateTime.Now.ToString();", "same answer")]
    [InlineData("return new System.Net.Http.HttpClient().ToString();", "does not compile")]
    [InlineData("while (true) { }", "8 seconds")]
    [InlineData("var l = new List<string>(); while (true) l.Add(new string('x', 100000));", "stopped the test run")]
    [InlineData("return F(age + 1);", "stopped the test run")]
    [InlineData("return 5;", "does not compile")]
    [InlineData("return \"123-45-6789\";", "social security")]
    public async Task Code_that_may_not_run_is_refused_with_a_reason(string body, string says)
    {
        string bad = "public static class P { public static string F(int age) { " + body + " } }\n";
        Report r = await Check(bad, Base);
        Assert.Equal("stuck", r.Verdict);
        Assert.Contains(says, r.Problem!.Message);
    }

    [Fact]
    public async Task An_exception_is_an_outcome()
    {
        Report r = await Check(Base.Replace("return", "if (age == 0) throw new InvalidOperationException(); return"), Base);
        Assert.Contains(r.Changes, c => c.To == "throws InvalidOperationException");
    }

    [Fact]
    public async Task Many_inputs_are_sampled_and_the_report_says_so()
    {
        string wide = "public static class P { public static bool F(int a, int b, int c, int d, int e, int f) { return a > 5 && b > 5 && c > 5 && d > 5 && e > 5 && a < 20 && b < 20 && c < 20 && d < 20 && e < 20 && f > 5 && f < 20; } }\n";
        Report r = await Check(wide, wide.Replace("a > 5", "a > 4"), wide);
        Assert.Equal((true, 20_000, "ready"), (r.Sampled, r.Cases, r.Verdict));
    }
}
