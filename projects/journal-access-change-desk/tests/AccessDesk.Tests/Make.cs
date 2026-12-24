using AccessDesk;

namespace AccessDesk.Tests;

static class Make
{
    public static DateOnly D(string s) => DateOnly.ParseExact(s, "yyyy-MM-dd");

    /// <summary>
    /// One library, one collection. "gone" left the collection at the end of 2026, "new" joined on 1 January 2027, "stay" never moved.
    /// The library paid for 2022 to 2026 and reads back to 2015 while it is current.
    /// </summary>
    public static Contracts Contracts(bool keeps = true, params Agreement[] more) => new(
        [new("lib", "Library", ["Library Net"]), new("other", "Other", ["Other Net"])],
        [new("stay", "Stay"), new("gone", "Gone"), new("new", "New"), new("solo", "Solo")],
        [new("pack", "stay", D("2015-01-01"), null), new("pack", "gone", D("2015-01-01"), D("2026-12-31")), new("pack", "new", D("2027-01-01"), null)],
        [new("a26", "lib", "pack", D("2022-01-01"), D("2026-12-31"), D("2015-01-01"), keeps, true), .. more]);

    public static readonly Agreement Signed27 = new("a27", "lib", "pack", D("2027-01-01"), D("2027-12-31"), D("2015-01-01"), true, true);

    public static AccessRow Row(Agreement a) => new("r-" + a.Id, a.Id, a.Customer, a.Product, a.Start, a.End, a.IssuesFrom, a.KeepsPaidYears);

    public static Site Site(Contracts c, int grace = 0, PackageRule rule = PackageRule.Today, params string[] skip) =>
        new(grace, rule, [.. c.Agreements.Where(a => a.Signed && !skip.Contains(a.Id)).Select(Row)], [new("g1", "lib", "198.18.0.0/24")], []);

    public static Read Read(string title, string issued, string network = "Library Net", string address = "198.18.0.9", string date = "2027-02-05", int count = 1) =>
        new(D(date), address, network, title, D(issued), false, false, count);
}
