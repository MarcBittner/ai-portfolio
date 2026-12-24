namespace AccessDesk;

public record Fix(string Label, string Note, Change Change);
public record Example(Read Read, string Title, string Reader, Decision Live, Decision Owed);
public record Cause(string Id, string Kind, string Headline, string Explain, List<string> Who, int LockedOut, int Leaked, Example Example, List<Fix> Fixes);
/// <summary>A library the site refuses with good reason. RowId is the access row a person could keep open for longer.</summary>
public record RightRefusal(string Who, string Why, int Reads, string? RowId, DateOnly? Until);

/// <summary>Sorts every fault of the week by what has to be repaired, not by who complained.</summary>
public sealed class Diagnosis(Replay replay, Site site)
{
    readonly Rules _rules = replay.Rules;
    readonly Contracts _contracts = replay.Rules.Contracts;

    public List<Cause> Causes(List<Judged> all) => [.. all
        .Where(j => j.Verdict is Verdict.LockedOut or Verdict.Leaked)
        .GroupBy(Key).Select(g => Describe(g.Key.Kind, g.Key.Id, [.. g])).OrderByDescending(c => c.LockedOut + c.Leaked)];

    (string Kind, string Id) Key(Judged j)
    {
        if (!j.Live.Customers.Intersect(j.Owed.Customers).Any())
            return j.Verdict == Verdict.LockedOut ? ("network", j.Owed.Customers[0]) : ("range", _rules.RangesAt(site, j.Read.Address).First(r => r.Customer == RowOf(j)!.Customer).Id);
        if (j.Verdict == Verdict.LockedOut)
            return site.Rows.Any(r => Mirrored(r) && r.Agreement == j.Owed.LineId) ? ("package", "") : ("rows", "");
        var row = RowOf(j)!;
        return j.Live.Basis == Basis.Extra ? ("extra", row.Id) : j.Live.Basis == Basis.Grace ? ("grace", "") : Mirrored(row) ? ("package", "") : ("rows", "");
    }

    AccessRow? RowOf(Judged j) => site.Rows.Find(r => r.Id == j.Live.LineId);
    bool Mirrored(AccessRow r) => _contracts.Agreements.Any(a => a.Id == r.Agreement && Changes.Mirrors(r, a));

    Cause Describe(string kind, string id, List<Judged> found)
    {
        var locked = found.Where(j => j.Verdict == Verdict.LockedOut).ToList();
        var who = found.Select(replay.Reader).Distinct().ToList();
        var (headline, explain, fixes) = kind switch
        {
            "rows" => Rows(found, locked),
            "network" => Network(id, locked),
            "range" => Range(id),
            "package" => Package(locked),
            "extra" => ("Extra time is letting unpaid reads in", "Somebody kept this library open by hand while nothing was signed.",
                [new($"End the extra time of {who[0]}", "The library is refused until it signs.", new("giveTime", RowId: id))]),
            _ => Grace(found),
        };
        var top = found.OrderByDescending(j => j.Verdict == Verdict.LockedOut).ThenByDescending(j => j.Read.Count).First();
        return new(kind + ":" + id, kind, headline, explain, who, locked.Sum(j => j.Read.Count), found.Except(locked).Sum(j => j.Read.Count),
            new(top.Read, _rules.TitleName(top.Read.Title), replay.Reader(top), top.Live, top.Owed), fixes);
    }

    (string, string, List<Fix>) Rows(List<Judged> found, List<Judged> locked)
    {
        var ids = locked.Select(j => j.Owed.LineId!).Concat(found.Except(locked).Select(j => RowOf(j)!.Agreement)).Distinct().ToList();
        var signed = _contracts.Agreements.Where(a => a.Signed && ids.Contains(a.Id)).ToList();
        var orphans = found.Except(locked).Select(j => RowOf(j)!).Where(r => signed.All(a => a.Id != r.Agreement)).Select(r => r.Id).Distinct().ToList();
        var fixes = new List<Fix>();
        var overdue = locked.Select(j => (Owed: j, Rows: site.Rows.Where(r => j.Owed.Customers.Contains(r.Customer) && r.End < j.Read.Date).ToList()))
            .Where(x => x.Rows.Count > 0).Select(x => x.Owed.Read.Date.DayNumber - x.Rows.Max(r => r.End).DayNumber).DefaultIfEmpty(0).Max();
        var days = (overdue + 29) / 30 * 30;
        if (days > site.GraceDays && days <= Changes.MaxGrace)
            fixes.Add(new($"Raise the grace period to {days} days", $"One setting, every library. It is {site.GraceDays} now, and the longest gap in the log is {overdue}.", new("setGrace", Days: days)));
        fixes.Add(new(signed.Count > 0 ? $"Load the {Say.Count(signed.Count, "signed agreement")}" : "Close the rows without an agreement", "Copies dates, issues and kept years from the agreement into the access row.",
            new("loadAgreements", Agreements: [.. signed.Select(a => a.Id)], Rows: orphans)));
        return locked.Count > 0
            ? ($"{Say.Count(signed.Count, "signed agreement")} never reached the site", "The renewal is signed, but the access row still has the old end date. When the grace period ran out, the site shut the library out.", fixes)
            : ("Access rows are more generous than the agreement", "The row on the site and the signed agreement do not say the same.", fixes);
    }

    (string, string, List<Fix>) Network(string customer, List<Judged> locked)
    {
        var name = _rules.CustomerName(customer);
        var ours = locked.Select(j => Net.Address(j.Read.Address)).Distinct().ToList();
        var foreign = replay.Log.Where(r => !_rules.Readers(site, r.Address, r.Network).Contains(customer)).Select(r => Net.Address(r.Address))
            .Concat(site.Ranges.Where(r => r.Customer != customer).SelectMany(r => Net.ParseMany(r.Block))).Distinct().ToList();
        var (blocks, contested) = Net.Cover(ours, foreign);
        var around = ours.GroupBy(a => a.V6).Select(g => Net.Around([.. g])).ToList();
        var fixes = new List<Fix>();
        var one = string.Join(" and ", around);
        if (blocks.Count > around.Count && around.All(b => b.Length >= (b.V6 ? 32 : 16)))
            fixes.Add(new($"Add {one}", $"The one block around all {ours.Count} new addresses.", new("addRanges", customer, Ranges: [.. around.Select(b => b.ToString())])));
        if (blocks.Count > 0)
            fixes.Add(new($"Add {string.Join(" and ", blocks)}", $"The tightest blocks around the same addresses that touch nobody else in the log.{(contested.Count > 0 ? $" {string.Join(", ", contested)} is left out: somebody else uses it too." : "")}",
                new("addRanges", customer, Ranges: [.. blocks.Select(b => b.ToString())])));
        return ($"{name} reads from a network the site does not know", $"The agreement is in order. The readers come from {Say.Count(ours.Count, "address", "addresses")} outside every registered range, so the site takes them for strangers.", fixes);
    }

    (string, string, List<Fix>) Range(string id)
    {
        var range = site.Ranges.Find(r => r.Id == id)!;
        var name = _rules.CustomerName(range.Customer);
        var within = Net.ParseMany(range.Block);
        var inside = replay.Log.Select(r => (Address: Net.Address(r.Address), Ours: _rules.Readers(site, r.Address, r.Network).Contains(range.Customer))).Where(x => within.Any(b => b.Contains(x.Address))).ToList();
        var (blocks, _) = Net.Cover([.. inside.Where(x => x.Ours).Select(x => x.Address)], [.. inside.Where(x => !x.Ours).Select(x => x.Address)], within);
        List<Fix> fixes = [new($"Remove {range.Block}", "Takes the whole range away from the library.", new("replaceRange", RangeId: id, Ranges: []))];
        if (blocks.Count > 0)
            fixes.Add(new($"Narrow it to {string.Join(" and ", blocks)}", "Keeps the part where the library still reads.", new("replaceRange", RangeId: id, Ranges: [.. blocks.Select(b => b.ToString())])));
        return ($"Strangers read through a range of {name}", $"Part of {range.Block} now belongs to another network. Everybody on it reads as {name}, free of charge.", fixes);
    }

    (string, string, List<Fix>) Package(List<Judged> locked)
    {
        var titles = locked.Select(j => j.Read.Title).Distinct().ToList();
        var fixes = new List<Fix>();
        var until = new DateOnly(replay.Today.Year, 12, 31);
        var holds = locked.Select(j => new Hold(_contracts.Agreements.Find(a => a.Id == j.Owed.LineId)!.Product, j.Read.Title, until)).Distinct().ToList();
        if (holds.Count > 0)
            fixes.Add(new($"Put {string.Join(", ", titles.Select(_rules.TitleName))} back until {Say.Day(until)}", "Undoes the title's exit from the collection on the site.", new("holdTitles", Holds: holds)));
        fixes.Add(new("Judge paid years by the issue date", "Asks what the collection held when the issue came out, not what it holds today.", new("setPackageRule", Rule: PackageRule.IssueDate)));
        return titles.Count > 0
            ? ($"Paid years of {string.Join(", ", titles.Select(_rules.TitleName))} vanished", "The title left the collection. Libraries keep the years they paid for, but the site only looks at what the collection holds today.", fixes)
            : ("Kept years include titles nobody bought", "The site looks at what the collection holds today, not at what it held when the issue came out.", fixes);
    }

    (string, string, List<Fix>) Grace(List<Judged> found)
    {
        var days = found.Min(j => j.Read.Date.DayNumber - RowOf(j)!.End.DayNumber) - 1;
        return ("The grace period lets unpaid reads in", $"The grace period is {Say.Count(site.GraceDays, "day")} for every library, also for those that signed nothing.",
            [new($"Cut the grace period to {Say.Count(days, "day")}", "The longest period at which none of these reads would open.", new("setGrace", Days: days))]);
    }

    public List<RightRefusal> RightRefusals(List<Judged> all) => [.. all.Where(j => j.Verdict == Verdict.RightlyRefused)
        .GroupBy(j => j.Owed.Customers.Count > 0 ? j.Owed.Customers[0] : "").Select(g =>
        {
            var reads = g.Sum(j => j.Read.Count);
            if (g.Key == "") return new RightRefusal("Readers from no library", $"Networks such as {string.Join(", ", g.Select(replay.Reader).Distinct().Take(3))}.", reads, null, null);
            var customer = _contracts.Agreements.Where(a => a.Customer == g.Key).ToList();
            var unsigned = customer.Find(a => !a.Signed && a.End >= replay.Today);
            var ended = customer.Where(a => a.Signed).All(a => a.End < replay.Today);
            // More time only helps where the site ran out of agreement, not where the title or the year was never bought.
            var last = ended ? site.Rows.Where(r => r.Customer == g.Key && r.End < replay.Today).MaxBy(r => r.End) : null;
            var why = unsigned != null ? $"Agreement {unsigned.Id} is not signed yet." : ended ? "Did not renew." : "Asked for issues outside its agreement.";
            return new(_rules.CustomerName(g.Key), why, reads, last?.Id, last?.ExtraUntil);
        }).OrderByDescending(r => r.RowId != null).ThenByDescending(r => r.Reads)];
}
