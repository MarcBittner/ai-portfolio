using EditReview;

public class ReviewTests
{
    static readonly Reviewer Reviewer = new(new Runner());

    public static Change Sample(string id) => Samples.All.Single(s => s.Id == id).Change;

    static Task<Review> Run(string before, string after, string? tests = null) =>
        Reviewer.ReviewAsync(new Change("", before, after, tests));

    static string Rule(string body, string args = "int a, int b") =>
        $"public static class R\n{{\n    public static int F({args})\n    {{\n{body}\n    }}\n}}\n";

    static Condition Unusual(Behaviour b) => Assert.Single(b.Facts, f => f.Unusual);

    // Worked out by hand from the two versions of the refill rule:
    // no hematocrit used to wait for a lab and now ships;
    // 7 days on hand used to go on to the later checks (ship or wait for a lab) and is now too early;
    // a 90-day order used to go to a doctor and now ships, or waits when the lab is 91 to 180 days old.
    [Fact]
    public async Task Refill_sample_shows_the_five_differences_and_the_edit_behind_each()
    {
        var r = await Reviewer.ReviewAsync(Sample("refill"));

        Assert.All(r.AgentTests, t => Assert.True(t.Passed));
        Assert.Equal(7, r.AgentTests.Count);
        Assert.Empty(r.Shared);
        var found = r.ToDecide.Select(b => $"{b.From} > {b.To}").Order().ToArray();
        Assert.Equal(
            ["DoctorReview > HoldForLab", "DoctorReview > Ship", "HoldForLab > Ship", "HoldForLab > TooEarly", "Ship > TooEarly"], found);

        var hematocrit = r.ToDecide.Single(b => b.From == "HoldForLab" && b.To == "Ship");
        Assert.Equal("Hematocrit", Unusual(hematocrit).Name);
        Assert.Equal("missing", Unusual(hematocrit).When);
        var edit = r.Edits.Single(e => e.Behaviours.Contains(hematocrit));
        Assert.Contains(edit.Hunks.SelectMany(h => h.Removed), l => l.Contains("Hematocrit == null"));
        Assert.Equal(0, edit.TestsThatNotice);

        var seven = r.ToDecide.Single(b => b.From == "Ship");
        Assert.Equal(("DaysOnHand", "exactly 7"), (Unusual(seven).Name, Unusual(seven).When));

        var lab = r.ToDecide.Single(b => b.To == "HoldForLab");
        Assert.Equal("Days90", lab.Facts.Single(f => f.Name == "Supply").When);
        Assert.Equal("91 to 180", lab.Facts.Single(f => f.Name == "LabAgeDays").When);
    }

    [Fact]
    public async Task An_edit_that_only_moves_a_number_into_a_constant_changes_nothing()
    {
        var r = await Reviewer.ReviewAsync(Sample("refill"));
        var edit = r.Edits.Single(e => e.Hunks.SelectMany(h => h.Added).Any(l => l.Contains("const int VisitLimitDays")));
        Assert.Empty(edit.Behaviours);
        Assert.Equal(2, edit.Hunks.Count);
    }

    [Fact]
    public async Task Clean_rewrite_shows_no_difference()
    {
        var r = await Reviewer.ReviewAsync(Sample("panel"));
        Assert.Empty(r.ToDecide);
        Assert.Empty(r.Overlaps);
        Assert.True(r.Cases > 1000);
    }

    [Fact]
    public async Task Refund_sample_finds_the_double_payment_and_the_rounding()
    {
        var r = await Reviewer.ReviewAsync(Sample("pause"));
        var paidTwice = r.ToDecide.Single(b => b.From == "0");
        Assert.Equal("true", paidTwice.Facts.Single(f => f.Name == "alreadyPaidOut").Value);
        Assert.Equal("0 to 3", paidTwice.Facts.Single(f => f.Name == "daysUsed").When);
        var rounding = r.ToDecide.Single(b => b.To == "a lower amount");
        var cents = decimal.Parse(rounding.Example.Before.Text) - decimal.Parse(rounding.Example.After.Text);
        Assert.Equal(0.01m, cents);
        // By hand: with 5 of 30 days left, 99.99 gives 16.665 and 100.11 gives 16.685. Both end on half a cent and round differently.
        // So one price must not be called the only one.
        Assert.All(rounding.Facts.Where(f => f.Unusual), f => Assert.DoesNotContain("exactly", f.When));
    }

    [Fact]
    public async Task The_same_input_is_counted_once()
    {
        var change = new Change("", Rule("        return a && b ? 1 : 0;", "bool a, bool b"), Rule("        return a ? 1 : 0;", "bool a, bool b"), null);
        var r = await Reviewer.ReviewAsync(change);
        Assert.Equal(4, r.Cases);
        Assert.False(r.Partial);
        // All there is was tried, so four inputs are enough here.
        var check = await new Corrector(Reviewer, new ModelGateway(null)).CheckAsync(new(change, r.ToDecide.Select(b => new Decision(b.Id, false)).ToList()));
        Assert.True(check.Ready, string.Join("; ", check.Blocks));
    }

    [Fact]
    public async Task Overflow_and_missing_values_are_reported_as_what_they_throw()
    {
        var r = await Run(Rule("        return a ?? 0;", "int? a"), Rule("        return a.Value;", "int? a"));
        var b = Assert.Single(r.ToDecide);
        Assert.Equal("throws InvalidOperationException", b.To);
    }

    [Fact]
    public async Task Two_edits_that_only_matter_together_are_shown_as_shared()
    {
        var before = Rule("        if (a == 5) return 1;\n        // one\n        if (a == 5) return 1;\n        return 0;", "int a");
        var after = Rule("        if (a == 6) return 1;\n        // one\n        if (a == 6) return 1;\n        return 0;", "int a");
        var r = await Run(before, after);
        Assert.Contains(r.Shared, b => b.From == "a number" && b.To == "0" && b.Edits.Count == 2);
    }

    [Fact]
    public async Task A_new_field_is_fed_to_the_new_version_only()
    {
        const string rec = "public record Q(int Days{0});\npublic static class R\n{{\n    public static bool F(Q q)\n    {{\n        return {1};\n    }}\n}}\n";
        var r = await Run(string.Format(rec, "", "q.Days > 3"), string.Format(rec, ", bool Vip = false", "q.Days > 3 || q.Vip"));
        var b = Assert.Single(r.ToDecide);
        Assert.Equal(("Vip", "true"), (Unusual(b).Name, Unusual(b).Value));
    }

    [Fact]
    public async Task Lists_are_tried_empty_and_filled()
    {
        const string code = "using System.Collections.Generic;\nusing System.Linq;\npublic record Line(int Qty);\npublic static class R\n{{\n    public static int F(IReadOnlyList<Line> lines)\n    {{\n        return {0};\n    }}\n}}\n";
        var r = await Run(string.Format(code, "lines.Sum(l => l.Qty)"), string.Format(code, "lines.Max(l => l.Qty)"));
        Assert.Contains(r.ToDecide, b => b.To == "throws InvalidOperationException");
        Assert.Contains(r.ToDecide, b => b.To == "a lower number");
    }

    [Fact]
    public async Task A_version_that_never_finishes_is_named_with_its_input()
    {
        var r = await Run(Rule("        return a;", "int a"), Rule("        while (a == 7) { }\n        return a;", "int a"));
        Assert.Equal("the agent's code", r.Stuck!.Variant);
        Assert.Contains("a: 7", r.Stuck.What);
        Assert.Contains("did not finish", r.Stuck.Problem);
    }

    [Fact]
    public async Task Endless_recursion_ends_the_run_and_not_the_app()
    {
        var r = await Run(Rule("        return a;", "int a"), Rule("        return a == 7 ? F(a) + 1 : a;", "int a"));
        Assert.Contains("a: 7", r.Stuck!.What);
        Assert.NotEmpty((await Reviewer.ReviewAsync(Sample("panel"))).Edits);
    }

    [Theory]
    [InlineData("System.IO.File.Delete(\"/x\"); return 0;", "File")]
    [InlineData("return System.Environment.ProcessId;", "Environment")]
    [InlineData("return typeof(int).Assembly.GetHashCode();", "typeof")]
    [InlineData("return (int)System.DateTime.Now.Ticks;", "clock")]
    [InlineData("return a.GetType().Name.Length;", "GetType")]
    [InlineData("System.Func<int> f = () => 1; return f.Method.Name.Length;", "Delegate")]
    [InlineData("return System.Diagnostics.Process.GetCurrentProcess().Id;", "Process")]
    [InlineData("return System.Random.Shared.Next();", "Random")]
    [InlineData("dynamic d = a; return d.Foo();", "dynamic")]
    [InlineData("return System.Runtime.InteropServices.Marshal.SizeOf(a);", "Marshal")]
    [InlineData("return System.Activator.CreateInstance<int>();", "Activator")]
    [InlineData("var s = $\"{a,999999999}\"; return s.Length;", "alignment")]
    public async Task Code_that_reaches_outside_the_rule_is_refused(string body, string named)
    {
        var e = await Assert.ThrowsAsync<InputException>(() => Run(Rule("        return a;", "int a"), Rule("        " + body, "int a")));
        Assert.Contains(named, e.Message);
    }

    [Theory]
    [InlineData("", "public class X {}", "old code")]
    [InlineData("public static class R { public static int F(int a) => a; }", "public static class R { public static int F(int a) => a }", "Line 1")]
    [InlineData("public static class R { public static int F(int a) => a; }", "hello <b>x</b>", "does not compile")]
    [InlineData("public static class R { public static int F(int a) => a; }", "broken", "'broken' could not be found")]
    [InlineData("public static class R { public static int F(int a) => a; }", "public static class R { public static int G(int a) => a; }", "same public method")]
    [InlineData("public static class R { public static int F(System.Text.StringBuilder a) => 1; }", "public static class R { public static int F(System.Text.StringBuilder a) => 2; }", "StringBuilder")]
    [InlineData("public static class R { public static void F(int a) { } }", "public static class R { public static void F(int a) { return; } }", "returns nothing")]
    public async Task Wrong_input_gets_a_plain_answer(string before, string after, string says)
    {
        var e = await Assert.ThrowsAsync<InputException>(() => Run(before, after));
        Assert.Contains(says, e.Message);
    }

    [Fact]
    public async Task A_slow_rule_still_shows_the_difference_and_is_not_signed_off()
    {
        const string slow = "        var x = 0L;\n        for (var i = 0; i < 40000000; i++) x += i % 3;\n        return x > 0 ? a{0} : 0;";
        var change = new Change("", Rule(slow.Replace("{0}", ""), "int a"), Rule(slow.Replace("{0}", " + 1"), "int a"), null);
        var r = await Reviewer.ReviewAsync(change);
        Assert.True(r.Partial);
        Assert.NotEmpty(r.ToDecide);
        var check = await new Corrector(Reviewer, new ModelGateway(null)).CheckAsync(new(change, r.ToDecide.Select(b => new Decision(b.Id, true)).ToList()));
        Assert.False(check.Ready);
        Assert.Contains(check.Blocks, b => b.Contains("too few"));
    }

    [Fact]
    public async Task The_same_change_gives_the_same_answer_twice()
    {
        var a = await new Reviewer(new Runner()).ReviewAsync(Sample("refill"));
        var b = await new Reviewer(new Runner()).ReviewAsync(Sample("refill"));
        Assert.Equal(a.Cases, b.Cases);
        Assert.Equal(a.ToDecide.Select(x => x.Id), b.ToDecide.Select(x => x.Id));
        Assert.Equal(a.ToDecide.SelectMany(x => x.Example.Values), b.ToDecide.SelectMany(x => x.Example.Values));
    }
}
