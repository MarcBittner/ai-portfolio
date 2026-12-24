using System.Runtime.CompilerServices;

namespace AccessDesk;

/// <summary>
/// Answers the same question twice: what the delivery site does with a reader, and what the signed agreements owe that reader.
/// Every fault this tool finds is a difference between the two answers.
/// </summary>
public sealed class Rules(Contracts contracts)
{
    sealed record Index(List<(Net Block, AddressRange Range)> Blocks, ILookup<string, AccessRow> Rows);
    record Line(string Id, string Product, DateOnly Start, DateOnly End, DateOnly IssuesFrom, bool Keeps);

    readonly ConditionalWeakTable<Site, Index> _sites = [];
    readonly ILookup<(string, string), Membership> _packages = contracts.Packages.ToLookup(m => (m.Package, m.Title));
    readonly HashSet<string> _packageIds = [.. contracts.Packages.Select(m => m.Package)];
    readonly ILookup<string, Agreement> _agreements = contracts.Agreements.ToLookup(a => a.Customer);
    readonly Dictionary<string, Customer> _customers = contracts.Customers.ToDictionary(c => c.Id);
    readonly Dictionary<string, Title> _titles = contracts.Titles.ToDictionary(t => t.Id);
    readonly ILookup<string, Customer> _networks = contracts.Customers.SelectMany(c => c.Networks.Select(n => (n, c))).ToLookup(x => x.n, x => x.c, StringComparer.OrdinalIgnoreCase);

    public Contracts Contracts => contracts;
    public string CustomerName(string id) => _customers.TryGetValue(id, out var c) ? c.Name : id;
    public string TitleName(string id) => _titles.TryGetValue(id, out var t) ? t.Name : id;
    public ILookup<string, AccessRow> RowsOf(Site site) => Of(site).Rows;

    Index Of(Site site) => _sites.GetValue(site, s => new(
        [.. s.Ranges.SelectMany(r => Net.ParseMany(r.Block).Select(b => (b, r)))], s.Rows.ToLookup(r => r.Customer)));

    public List<AddressRange> RangesAt(Site site, string address)
    {
        var a = Net.Address(address);
        return [.. Of(site).Blocks.Where(b => b.Block.Contains(a)).Select(b => b.Range).Distinct()];
    }

    public Decision Live(Site site, DateOnly read, string address, string title, DateOnly issued, bool free)
    {
        if (free) return Free;
        var ranges = RangesAt(site, address);
        if (ranges.Count == 0) return new(false, Basis.None, null, [], [new("Whose address is this?", $"Nobody's. {address} is in no registered range.", false)]);
        var customers = ranges.Select(r => r.Customer).Distinct().ToList();
        var who = new Step("Whose address is this?", string.Join(", ", ranges.Select(r => $"{CustomerName(r.Customer)} ({r.Block})")), true);
        return Live(site, customers, read, title, issued, [who]);
    }

    public Decision Live(Site site, List<string> customers, DateOnly read, string title, DateOnly issued, List<Step>? steps = null)
    {
        var lines = customers.SelectMany(c => Of(site).Rows[c]).Select(r =>
        {
            var grace = r.End.AddDays(site.GraceDays);
            var (until, basis) = r.ExtraUntil is { } extra && extra > grace ? (extra, Basis.Extra) : (grace, Basis.Grace);
            return (new Line(r.Id, r.Product, r.Start, r.End, r.IssuesFrom, r.KeepsPaidYears), until, basis);
        });
        return Decide("Access row", lines, customers, read, title, issued, site.Holds, site.PackageRule == PackageRule.IssueDate, steps ?? [], "no access row");
    }

    /// <summary>
    /// Who the reader is comes from the owner of the network, not from the registered ranges, because those may be the fault.
    /// Only when the log names no owner do the ranges of the published site vouch for the address.
    /// </summary>
    public Decision Owed(Site vouching, DateOnly read, string address, string network, string title, DateOnly issued, bool free)
    {
        if (free) return Free;
        var customers = Readers(vouching, address, network);
        if (customers.Count == 0)
            return new(false, Basis.None, null, [], [new("Which library is this reader from?", network == "" ? "The log names no network owner, and no range vouches for the address." : $"None. The network belongs to {network}.", false)]);
        var who = new Step("Which library is this reader from?", $"{string.Join(", ", customers.Select(CustomerName))}, by {(network == "" ? "registered range" : "the owner of the network")}", true);
        return Owed(customers, read, title, issued, [who]);
    }

    public Decision Owed(List<string> customers, DateOnly read, string title, DateOnly issued, List<Step>? steps = null) =>
        Decide("Agreement", customers.SelectMany(c => _agreements[c]).Where(a => a.Signed).Select(a => (new Line(a.Id, a.Product, a.Start, a.End, a.IssuesFrom, a.KeepsPaidYears), a.End, Basis.Term)),
            customers, read, title, issued, [], true, steps ?? [], "no signed agreement");

    public List<string> Readers(Site vouching, string address, string network) => network != ""
        ? [.. _networks[network].Select(c => c.Id)]
        : [.. RangesAt(vouching, address).Select(r => r.Customer).Distinct()];

    static Decision Free => new(true, Basis.Free, null, [], [new("Is the article free to read?", "Yes, for everyone.", true)]);

    /// <summary>Is the title in the product on this day, and does it take a title held in by hand to say so?</summary>
    (bool In, bool ByHold) Contains(string product, string title, DateOnly day, List<Hold> holds)
    {
        if (!_packageIds.Contains(product)) return (product == title, false);
        if (_packages[(product, title)].Any(m => m.From <= day && !(m.To < day))) return (true, false);
        var held = holds.Any(h => h.Package == product && h.Title == title && day <= h.Until) && _packages[(product, title)].Any(m => m.To < day);
        return (held, held);
    }

    Decision Decide(string noun, IEnumerable<(Line Line, DateOnly Until, Basis Late)> lines, List<string> customers, DateOnly read, string title, DateOnly issued,
        List<Hold> holds, bool byIssueDate, List<Step> steps, string nothing)
    {
        var failed = new List<Step>();
        foreach (var (l, until, late) in lines)
        {
            if (l.Product != title && !_packages[(l.Product, title)].Any()) continue;
            var current = l.Start <= read && read <= until;
            var atRead = Contains(l.Product, title, read, holds);
            if (current && atRead.In && issued >= l.IssuesFrom)
            {
                var basis = read <= l.End ? Basis.Term : late;
                var note = basis switch { Basis.Grace => $", open until {Say.Day(until)} by the grace period", Basis.Extra => $", open until {Say.Day(until)} by extra time", _ => "" };
                return new(true, basis, l.Id, customers, [.. steps, new(Name(noun, l), $"Covers it. It runs {Say.Day(l.Start)} to {Say.Day(l.End)}{note}.", true)], atRead.ByHold);
            }
            var paidYear = l.Keeps && l.Start <= issued && issued <= l.End;
            var kept = paidYear ? Contains(l.Product, title, byIssueDate ? issued : read, holds) : default;
            if (kept.In) return new(true, Basis.Kept, l.Id, customers, [.. steps, new(Name(noun, l), $"Covers it. The library keeps the issues of {Say.Day(l.Start)} to {Say.Day(l.End)}, which it paid for.", true)], kept.ByHold);

            var why = read < l.Start ? $"Starts only on {Say.Day(l.Start)}."
                : current && !atRead.In ? $"The title is not in {l.Product} on the day of reading."
                : current ? $"Issues before {Say.Day(l.IssuesFrom)} are not included."
                : $"Ended on {Say.Day(l.End)}, {Say.Count(read.DayNumber - l.End.DayNumber, "day")} before the reading.";
            if (read >= l.Start)
                why += paidYear ? byIssueDate ? $" The title was not in {l.Product} when the issue came out, so it was not paid for." : $" The issue is from a paid year, but the site looks at what is in {l.Product} today, not at the issue date."
                    : l.Keeps ? " The issue is outside the paid years the library keeps." : " Paid years are not kept.";
            failed.Add(new(Name(noun, l), why, false));
        }
        if (failed.Count == 0) failed.Add(new(noun, $"There is {nothing} for this title.", false));
        return new(false, Basis.None, null, customers, [.. steps, .. failed]);
    }

    static string Name(string noun, Line l) => $"{noun} {l.Id} ({l.Product})";

    /// <summary>
    /// The days on which any answer about an issue date can change for this customer and title.
    /// Between two of them every issue gets the same answer, so testing one issue per stretch tests them all.
    /// </summary>
    public SortedSet<DateOnly> TurningPoints(string customer, string title, DateOnly today, params Site[] sites)
    {
        var days = new SortedSet<DateOnly> { DateOnly.MinValue };
        void Line(string product, DateOnly start, DateOnly end, DateOnly from)
        {
            if (product != title && !_packages[(product, title)].Any()) return;
            days.Add(start); days.Add(Next(end)); days.Add(from);
            foreach (var m in _packages[(product, title)]) { days.Add(m.From); if (m.To is { } to) days.Add(Next(to)); }
        }
        foreach (var a in _agreements[customer]) Line(a.Product, a.Start, a.End, a.IssuesFrom);
        foreach (var site in sites)
        {
            foreach (var r in Of(site).Rows[customer]) Line(r.Product, r.Start, r.End, r.IssuesFrom);
            foreach (var h in site.Holds.Where(h => h.Title == title)) days.Add(Next(h.Until));
        }
        days.RemoveWhere(d => d > today);
        return days;
    }

    static DateOnly Next(DateOnly d) => d == DateOnly.MaxValue ? d : d.AddDays(1);
}
