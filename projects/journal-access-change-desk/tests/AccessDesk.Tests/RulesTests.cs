using AccessDesk;
using static AccessDesk.Tests.Make;

namespace AccessDesk.Tests;

public class RulesTests
{
    static bool Owed(Contracts c, string title, string issued, string date = "2027-02-05", string network = "Library Net") =>
        new Rules(c).Owed(Site(c), D(date), "198.18.0.9", network, title, D(issued), false).Open;
    static Decision Live(Contracts c, Site s, string title, string issued, string date = "2027-02-05", string address = "198.18.0.9") =>
        new Rules(c).Live(s, D(date), address, title, D(issued), false);

    [Theory]
    // While the agreement runs: everything in the collection back to 2015, on the first and the last day.
    [InlineData("stay", "2015-01-01", "2022-01-01", true)]
    [InlineData("stay", "2014-12-31", "2026-12-31", false)]
    [InlineData("stay", "2026-12-31", "2026-12-31", true)]
    [InlineData("stay", "2021-12-31", "2021-12-31", false)]
    // After it ended: only issues published in the paid years, both ends included.
    [InlineData("stay", "2022-01-01", "2027-01-01", true)]
    [InlineData("stay", "2021-12-31", "2027-01-01", false)]
    [InlineData("stay", "2027-01-01", "2027-01-01", false)]
    // A title that left keeps its paid years; one that joined later was never paid for in 2024.
    [InlineData("gone", "2024-05-01", "2027-02-05", true)]
    [InlineData("new", "2024-05-01", "2027-02-05", false)]
    [InlineData("solo", "2024-05-01", "2026-02-05", false)]
    public void What_an_agreement_owes(string title, string issued, string read, bool owed) => Assert.Equal(owed, Owed(Contracts(), title, issued, read));

    [Fact]
    public void Without_the_keep_clause_nothing_is_owed_after_the_end()
    {
        Assert.True(Owed(Contracts(false), "stay", "2024-05-01", "2026-12-31"));
        Assert.False(Owed(Contracts(false), "stay", "2024-05-01", "2027-01-01"));
    }

    [Fact]
    public void A_renewal_does_not_buy_new_issues_of_a_title_that_left()
    {
        var c = Contracts(true, Signed27);
        Assert.False(Owed(c, "gone", "2027-01-15"));
        Assert.False(Owed(c, "gone", "2019-01-15"));
        Assert.True(Owed(c, "gone", "2026-01-15"));
        Assert.True(Owed(c, "new", "2024-05-01"));
    }

    [Fact]
    public void An_unsigned_agreement_owes_nothing() => Assert.False(Owed(Contracts(true, Signed27 with { Signed = false }), "stay", "2027-01-15"));

    [Fact]
    public void The_network_owner_decides_who_the_reader_is_even_inside_a_registered_range()
    {
        Assert.False(Owed(Contracts(), "stay", "2024-05-01", network: "Some Broadband"));
        Assert.True(Owed(Contracts(), "stay", "2024-05-01", network: ""));
    }

    [Fact]
    public void Judging_a_collection_as_it_is_today_fails_in_both_directions()
    {
        var c = Contracts();
        Assert.False(Live(c, Site(c), "gone", "2024-05-01").Open);
        Assert.True(Live(c, Site(c), "new", "2024-05-01").Open);
        var fixedSite = Site(c, rule: PackageRule.IssueDate);
        Assert.True(Live(c, fixedSite, "gone", "2024-05-01").Open);
        Assert.False(Live(c, fixedSite, "new", "2024-05-01").Open);
    }

    [Theory]
    [InlineData("2027-01-31", true)]
    [InlineData("2027-02-01", false)]
    public void Grace_of_31_days_ends_on_31_January(string read, bool open)
    {
        var c = Contracts(false);
        Assert.Equal(open, Live(c, Site(c, 31), "stay", "2027-01-10", read).Open);
    }

    [Fact]
    public void Extra_time_opens_the_term_but_adds_no_kept_years()
    {
        var c = Contracts();
        var s = Site(c);
        s = s with { Rows = [s.Rows[0] with { ExtraUntil = D("2027-02-28") }] };
        Assert.Equal(Basis.Extra, Live(c, s, "stay", "2027-01-10", "2027-02-28").Basis);
        Assert.False(Live(c, s, "stay", "2027-01-10", "2027-03-01").Open);
        Assert.True(Live(c, s, "stay", "2026-01-10", "2027-03-01").Open);
    }

    [Fact]
    public void An_unknown_address_is_refused_and_a_free_article_is_not()
    {
        var c = Contracts();
        Assert.False(Live(c, Site(c), "stay", "2024-05-01", address: "198.18.1.9").Open);
        Assert.True(new Rules(c).Live(Site(c), D("2027-02-05"), "198.18.1.9", "stay", D("2024-05-01"), true).Open);
    }

    [Fact]
    public void A_site_that_mirrors_the_agreements_and_judges_by_issue_date_agrees_with_them_on_every_day()
    {
        var random = new Random(7);
        DateOnly Day() => D("2020-01-01").AddDays(random.Next(0, 2600));
        for (var round = 0; round < 60; round++)
        {
            var agreements = Enumerable.Range(0, 3).Select(i =>
            {
                var start = Day();
                return new Agreement("x" + i, "lib", random.Next(3) == 0 ? "solo" : "pack", start, start.AddDays(random.Next(900)), start.AddDays(-random.Next(900)), random.Next(2) == 0, random.Next(4) > 0);
            }).ToArray();
            var c = Contracts(true, agreements);
            var s = Site(c, rule: PackageRule.IssueDate);
            for (var i = 0; i < 300; i++)
            {
                var read = Day();
                var issued = read.AddDays(-random.Next(1500));
                var title = c.Titles[random.Next(4)].Id;
                Assert.Equal(Owed(c, title, issued.ToString("yyyy-MM-dd"), read.ToString("yyyy-MM-dd")), Live(c, s, title, issued.ToString("yyyy-MM-dd"), read.ToString("yyyy-MM-dd")).Open);
            }
        }
    }
}
