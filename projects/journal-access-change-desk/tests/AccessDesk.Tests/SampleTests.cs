using AccessDesk;

namespace AccessDesk.Tests;

/// <summary>The expected numbers were added up by hand from log.csv before the code ran.</summary>
public class SampleTests
{
    readonly Replay _replay;
    readonly Site _site;

    public SampleTests()
    {
        var (contracts, site, log) = TableFile.Read(TableFile.Sample());
        (_replay, _site) = (new(contracts, log), site);
    }

    List<Cause> Causes(Site site) => new Diagnosis(_replay, site).Causes(_replay.All(site));
    Preview Try(Site site, Fix fix) => _replay.Try(site, fix.Change, []);

    [Fact]
    public void The_week_adds_up() => Assert.Equal(new Totals(784, 64, 0, 666, 213), _replay.Count(_site));

    [Fact]
    public void The_replay_gives_the_answers_the_site_logged() => Assert.All(_replay.All(_site), j => Assert.Equal(j.Read.Open, j.Live.Open));

    [Fact]
    public void Four_causes_explain_every_fault() =>
        Assert.Equal([("rows", 428, 0), ("network", 231, 0), ("package", 125, 21), ("range", 0, 43)], Causes(_site).Select(c => (c.Kind, c.LockedOut, c.Leaked)));

    [Fact]
    public void The_guided_path_finds_the_names_the_readme_gives()
    {
        var causes = Causes(_site);
        Assert.Equal(["2 signed agreements never reached the site", "Paid years of Fieldwork Methods Letters vanished"], new[] { causes[0].Headline, causes[2].Headline });
        Assert.Equal(["Raise the grace period to 60 days", "Load the 2 signed agreements"], causes[0].Fixes.Select(f => f.Label));
    }

    [Fact]
    public void Every_quick_fix_is_stopped_and_every_exact_fix_passes_once_its_turn_has_come()
    {
        foreach (var cause in Causes(_site))
        {
            Assert.Equal(2, cause.Fixes.Count);
            Assert.True(Try(_site, cause.Fixes[0]).Blocked, cause.Kind);
            Assert.Equal(cause.Kind == "package", Try(_site, cause.Fixes[1]).Blocked);
        }
    }

    /// <summary>
    /// Tarn Valley reads 2021 to 2025 issues of the title that joined in 2026. Its signed renewal covers them, but that is not loaded,
    /// and only the wrong rule lets them through. Correcting the rule first would shut the library out.
    /// </summary>
    [Fact]
    public void The_right_rule_at_the_wrong_moment_is_stopped_and_says_what_comes_first()
    {
        var rule = Causes(_site)[2].Fixes[1];
        var harm = Assert.Single(Try(_site, rule).Harms);
        Assert.Equal(("silentLockout", "Tarn Valley University"), (harm.Kind, harm.Who));
        Assert.Contains("Applied Listening Studies", harm.What);
        Assert.Contains("Load signed agreement A-112 first", harm.Why);
        var loaded = Try(_site, Causes(_site)[0].Fixes[1]).Site;
        Assert.False(Try(loaded, rule).Blocked);
    }

    /// <summary>"Load it first" would be nonsense here: the agreement is loaded, and the way back is what takes it off.</summary>
    [Fact]
    public void Going_back_says_which_loaded_agreement_it_takes_off_the_site()
    {
        var loaded = Try(_site, Causes(_site)[0].Fixes[1]).Site;
        var back = _replay.Try(loaded, new("restore", Version: 1), [new(1, default, "As loaded", null, _site, 784, 64)]);
        Assert.Equal(["St Brannoc Teaching Hospital", "Tarn Valley University"], back.Harms.Select(h => h.Who).Distinct().Order());
        Assert.All(back.Harms, h => Assert.DoesNotContain("first", h.Why));
        Assert.Contains(back.Harms, h => h.Why.Contains("takes signed agreement A-112 off the site"));
    }

    [Fact]
    public void Longer_grace_opens_three_libraries_that_signed_nothing_and_a_fourth_nobody_noticed()
    {
        var p = Try(_site, Causes(_site)[0].Fixes[0]);
        Assert.Equal(new Totals(356, 184, 0, 1094, 93), p.After);
        Assert.Equal(["Ellerby College", "Fennick University", "Lowick City Library"], p.Harms.Where(h => h.Kind == "newLeak").Select(h => h.Who).Distinct().Order());
        Assert.Contains(p.Harms, h => h is { Kind: "silentLeak", Who: "Quillon Research Institute" });
    }

    [Fact]
    public void The_wide_block_lets_a_broadband_network_in_and_overlaps_a_customer()
    {
        var fixes = Causes(_site)[1].Fixes;
        Assert.Equal("Add 198.18.64.0/18", fixes[0].Label);
        Assert.Equal("Add 198.18.64.0/20 and 198.18.100.0/23", fixes[1].Label);
        var p = Try(_site, fixes[0]);
        Assert.Equal(21, p.Harms.Where(h => h.Kind == "newLeak").Sum(h => h.Reads));
        Assert.Equal("Penhallow State University", Assert.Single(p.Harms, h => h.Kind == "overlap").Who);
    }

    [Fact]
    public void With_the_agreements_before_the_rule_the_exact_fixes_leave_nothing_wrong_for_any_library_title_or_issue_date()
    {
        foreach (var order in new[] { new[] { 0, 1, 2, 3 }, [3, 0, 2, 1], [1, 3, 0, 2] })
        {
            var site = _site;
            var kinds = order.Select(i => Causes(_site)[i].Kind).ToList();
            foreach (var kind in kinds)
            {
                var p = Try(site, Causes(site).Single(c => c.Kind == kind).Fixes[^1]);
                Assert.True(!p.Blocked, kind + string.Join("\n", p.Harms));
                site = p.Site;
            }
            Assert.Equal(new Totals(0, 0, 0, 1450, 277), _replay.Count(site));
            Assert.Empty(_replay.Silent(null, site));
        }
    }

    [Fact]
    public void After_a_forced_change_the_desk_names_it_as_the_new_cause_and_offers_the_way_back()
    {
        var site = Try(_site, Causes(_site)[0].Fixes[0]).Site;
        var grace = Causes(site).Single(c => c.Kind == "grace");
        // 120 newly opened, and 21 that were leaking before and now count as grace.
        Assert.Equal(141, grace.Leaked);
        Assert.Equal(31, grace.Fixes[0].Change.Days);

        var lowick = new Diagnosis(_replay, _site).RightRefusals(_replay.All(_site)).Single(r => r.Who == "Lowick City Library");
        var given = _replay.Try(_site, new("giveTime", RowId: lowick.RowId, Until: new(2026, 2, 28)), []);
        Assert.Equal((44, true), (given.After.Leaked - given.Before.Leaked, given.Blocked));
        var extra = Causes(given.Site).Single(c => c.Kind == "extra");
        Assert.Equal(_replay.Count(_site), Try(given.Site, extra.Fixes[0]).After);
    }

    [Fact]
    public void Tables_survive_a_round_trip()
    {
        var sample = TableFile.Sample();
        Assert.Equal(sample, TableFile.Write(_replay.Rules.Contracts, _site, _replay.Log));
    }

    [Fact]
    public void Bad_tables_are_refused_with_the_line()
    {
        var s = TableFile.Sample();
        void Says(string text, Tables t) => Assert.Contains(text, Assert.Throws<Refused>(() => TableFile.Read(t)).Message);
        Says("Reading log, line 2: Title \"XXX\" is not in the list.", s with { Log = "date,address,network,title,issued,free,answer,reads\n2026-02-01,198.18.0.1,,XXX,2025-01-01,no,open,1" });
        Says("the issue came out after it was read", s with { Log = "date,address,network,title,issued,free,answer,reads\n2026-02-01,198.18.0.1,,ARS,2026-03-01,no,open,1" });
        Says("nothing to replay", s with { Log = "date,address,network,title,issued,free,answer,reads" });
        Says("reads has to be", s with { Log = "date,address,network,title,issued,free,answer,reads\n2026-02-01,198.18.0.1,,ARS,2026-01-01,no,open,-4" });
        Says("Address ranges, line 2: 10.0.0.0/8 is a private", s with { Ranges = "id,customer,range\nN,tarn,10.0.0.0/8" });
        Says("used twice", s with { Titles = s.Titles + "ARS,Again\n" });
        Says("no column", s with { Agreements = "id,customer\nA,tarn" });
        Says("is empty", s with { Customers = "" });
        Says("2 cells", s with { Ranges = "id,customer,range\nN,tarn" });
        Says("from 0 to 120", s with { GraceDays = 999 });
    }
}
