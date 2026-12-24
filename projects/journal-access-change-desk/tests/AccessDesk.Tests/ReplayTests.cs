using AccessDesk;
using static AccessDesk.Tests.Make;

namespace AccessDesk.Tests;

public class ReplayTests
{
    static Preview Try(Contracts c, Site s, Change change, params Read[] log) => new Replay(c, [.. log]).Try(s, change, []);
    static string Kinds(Preview p) => string.Join(",", p.Harms.Select(h => h.Kind).Distinct().Order());

    [Fact]
    public void Counts_reads_not_lines()
    {
        var c = Contracts();
        var t = new Replay(c, [Read("gone", "2024-05-01", count: 7), Read("new", "2024-05-01", count: 3), Read("stay", "2024-05-01", count: 20), Read("stay", "2027-01-15", count: 4)]).Count(Site(c));
        Assert.Equal(new Totals(7, 3, 0, 20, 4), t);
    }

    [Fact]
    public void Longer_grace_helps_the_late_renewal_and_opens_the_door_for_the_library_that_left()
    {
        Agreement ended = new("b26", "other", "pack", D("2022-01-01"), D("2026-12-31"), D("2015-01-01"), false, true);
        var c = Contracts(true, Signed27, ended);
        var s = Site(c, 31, skip: "a27") with { Ranges = [new("g1", "lib", "198.18.0.0/24"), new("g2", "other", "198.18.1.0/24")] };
        Read[] log = [Read("stay", "2027-01-15", count: 50), Read("stay", "2027-01-15", "Other Net", "198.18.1.4", count: 8)];

        var broad = Try(c, s, new("setGrace", Days: 60), log);
        Assert.Equal(new Totals(50, 0, 0, 0, 8), broad.Before);
        Assert.Equal(new Totals(0, 8, 0, 50, 0), broad.After);
        Assert.True(broad.Blocked);

        // Without the other library's reads the log shows no harm at all, yet the door is just as open.
        var silent = Try(c, s, new("setGrace", Days: 60), log[0]);
        Assert.Equal(0, silent.After.Leaked);
        Assert.Equal("silentLeak", Kinds(silent));
        Assert.True(silent.Blocked);

        var narrow = Try(c, s, new("loadAgreements", Agreements: ["a27"]), log);
        Assert.Equal(new Totals(0, 0, 0, 50, 8), narrow.After);
        Assert.False(narrow.Blocked);
        Assert.Equal(50, narrow.Gains.Sum(g => g.Reads));
    }

    [Fact]
    public void Putting_a_title_back_gives_away_years_nobody_bought_and_the_issue_date_rule_does_not()
    {
        var c = Contracts(true, Signed27);
        var log = new[] { Read("gone", "2024-05-01", count: 30), Read("gone", "2027-01-15", count: 5) };
        var broad = Try(c, Site(c), new("holdTitles", Holds: [new("pack", "gone", D("2027-12-31"))]), log);
        Assert.Equal(new Totals(0, 5, 0, 30, 0), broad.After);
        Assert.Contains("newLeak", Kinds(broad));

        var narrow = Try(c, Site(c), new("setPackageRule", Rule: PackageRule.IssueDate), log);
        Assert.Equal(new Totals(0, 0, 0, 30, 5), narrow.After);
        Assert.False(narrow.Blocked);
    }

    [Fact]
    public void A_wide_range_lets_strangers_in_and_swallows_a_neighbour()
    {
        var c = Contracts();
        var s = Site(c) with { Ranges = [new("g1", "lib", "198.18.0.0/24"), new("g2", "other", "198.18.9.0/24")] };
        Read[] log = [Read("stay", "2024-05-01", address: "198.18.8.4", count: 12), Read("stay", "2024-05-01", "Some Broadband", "198.18.10.4", count: 2), Read("stay", "2024-05-01", "", "198.18.11.4", count: 1)];
        var wide = Try(c, s, new("addRanges", "lib", Ranges: ["198.18.8.0/22"]), log);
        Assert.Equal(new Totals(0, 2, 1, 12, 0), wide.After);
        Assert.Equal("newLeak,overlap,unproven", Kinds(wide));

        var tight = Try(c, s, new("addRanges", "lib", Ranges: ["198.18.8.0/24"]), log);
        Assert.Equal(new Totals(0, 0, 0, 12, 3), tight.After);
        Assert.False(tight.Blocked);
        Assert.Contains("256 addresses", tight.Unseen);
        Assert.Contains("1 of them", tight.Unseen);
    }

    [Fact]
    public void Removing_a_range_that_is_half_somebody_elses_locks_the_library_out()
    {
        var c = Contracts();
        Read[] log = [Read("stay", "2024-05-01", address: "198.18.0.9", count: 9), Read("stay", "2024-05-01", "Some Broadband", "198.18.0.200", count: 4)];
        var all = Try(c, Site(c), new("replaceRange", RangeId: "g1", Ranges: []), log);
        Assert.Equal("newLockout", Kinds(all));
        var half = Try(c, Site(c), new("replaceRange", RangeId: "g1", Ranges: ["198.18.0.0/25"]), log);
        Assert.Equal(new Totals(0, 0, 0, 9, 4), half.After);
        Assert.False(half.Blocked);
    }

    [Fact]
    public void Silent_checks_find_a_single_wrong_day()
    {
        // The row starts one day late, so exactly the issues of 1 January 2022 are missing among the kept years.
        var c = Contracts();
        var right = Site(c);
        var late = right with { Rows = [right.Rows[0] with { Start = D("2022-01-02") }] };
        var p = new Replay(c, [Read("stay", "2024-05-01")]).Try(right, new("restore", Version: 1), [new(1, default, "x", null, late, 0, 0)]);
        var harm = Assert.Single(p.Harms);
        Assert.Equal("silentLockout", harm.Kind);
        Assert.Contains("1 Jan 2022 to 1 Jan 2022", harm.What);
    }

    [Fact]
    public void A_change_that_changes_nothing_or_names_nothing_is_refused()
    {
        var c = Contracts();
        foreach (var bad in new Change[]
        {
            new("setGrace", Days: 0), new("setGrace", Days: -1), new("setGrace", Days: 4000), new("setGrace"), new("nonsense"),
            new("addRanges", "lib", Ranges: ["198.18.0.0/25"]), new("addRanges", "nobody", Ranges: ["198.18.5.0/24"]), new("addRanges", "lib", Ranges: ["10.0.0.0/24"]), new("addRanges", "lib", Ranges: [null!]),
            new("replaceRange", RangeId: "g9", Ranges: []), new("replaceRange", RangeId: "g1", Ranges: ["198.18.4.0/24"]),
            new("loadAgreements", Agreements: ["zz"]), new("loadAgreements", Agreements: ["a26"]), new("setPackageRule", Rule: PackageRule.Today),
            new("giveTime", RowId: "r-a26"), new("giveTime", RowId: "zz", Until: D("2027-03-01")), new("holdTitles", Holds: [new("pack", "stay", D("2027-03-01"))]), new("restore", Version: 3),
        })
            Assert.Throws<Refused>(() => Try(c, Site(c), bad));
    }

    [Fact]
    public void The_silent_check_equals_trying_every_day()
    {
        var random = new Random(11);
        DateOnly Day(int span = 1500) => D("2023-01-01").AddDays(random.Next(span));
        for (var round = 0; round < 25; round++)
        {
            Agreement One(string id) { var start = Day(); return new(id, "lib", "pack", start, start.AddDays(random.Next(700)), start.AddDays(-random.Next(400)), random.Next(2) == 0, true); }
            var c = Contracts(true, One("x1"), One("x2"));
            var before = Site(c, rule: PackageRule.IssueDate);
            var after = before with { GraceDays = random.Next(200), PackageRule = (PackageRule)random.Next(2), Rows = [.. before.Rows.Skip(random.Next(2))] };
            var today = D("2027-02-05");
            var log = Read("stay", "2024-05-01", "Nobody", "198.19.0.1");
            var spans = new Replay(c, [log]).Silent(before, after).Where(x => x.Customer == "lib").ToList();
            var rules = new Rules(c);
            foreach (var title in c.Titles)
                for (var issued = D("2021-06-01"); issued <= today; issued = issued.AddDays(1))
                {
                    var live = rules.Live(after, today, "198.18.0.9", title.Id, issued, false).Open;
                    var owed = rules.Owed(before, today, "198.18.0.9", "Library Net", title.Id, issued, false).Open;
                    var was = rules.Live(before, today, "198.18.0.9", title.Id, issued, false).Open;
                    var told = spans.SingleOrDefault(x => x.Title == title.Id && x.From <= issued && issued <= x.To);
                    Assert.Equal(live != owed && live != was, told != null);
                    if (told != null) Assert.Equal(live, told.Leak);
                }
        }
    }
}
