namespace AccessDesk;

public record Change(string Kind, string? Customer = null, string? RangeId = null, List<string>? Ranges = null, List<string>? Agreements = null,
    List<string>? Rows = null, int? Days = null, string? RowId = null, DateOnly? Until = null, PackageRule? Rule = null, List<Hold>? Holds = null, int? Version = null);

public record Version(int Number, DateTime At, string What, string? Reason, Site Site, int LockedOut, int Leaked);

public static class Changes
{
    public const int MaxGrace = 120;

    public static AccessRow RowFor(Agreement a, string id) => new(id, a.Id, a.Customer, a.Product, a.Start, a.End, a.IssuesFrom, a.KeepsPaidYears);
    public static bool Mirrors(AccessRow r, Agreement a) => a.Signed && RowFor(a, r.Id) == r with { ExtraUntil = null };

    /// <summary>Returns the site after the change and says in one line what was done. The site passed in is not altered.</summary>
    public static (Site Site, string What) Apply(Contracts contracts, Site site, Change change, IReadOnlyList<Version> versions)
    {
        var name = new Rules(contracts).CustomerName;
        switch (change.Kind)
        {
            case "addRanges":
            {
                if (contracts.Customers.All(c => c.Id != change.Customer)) throw new Refused("Choose a library for the range.");
                var blocks = Blocks(change.Ranges);
                if (blocks.Count == 0) throw new Refused("Type at least one address range.");
                var own = site.Ranges.Where(r => r.Customer == change.Customer).SelectMany(r => Net.ParseMany(r.Block)).ToList();
                blocks.RemoveAll(b => own.Any(o => o.Contains(b)));
                if (blocks.Count == 0) throw new Refused($"{name(change.Customer!)} already has that range.");
                var ranges = site.Ranges.ToList();
                foreach (var b in blocks) ranges.Add(new(FreeId("g", ranges.Select(r => r.Id)), change.Customer!, b.ToString()));
                return (site with { Ranges = ranges }, $"Add {string.Join(" and ", blocks)} to {name(change.Customer!)}");
            }
            case "replaceRange":
            {
                var old = site.Ranges.Find(r => r.Id == change.RangeId) ?? throw new Refused("That range is no longer registered.");
                var blocks = Blocks(change.Ranges);
                var before = Net.ParseMany(old.Block);
                if (blocks.Any(b => !before.Any(o => o.Contains(b)))) throw new Refused($"A narrower range has to lie inside {old.Block}.");
                if (blocks.SequenceEqual(before)) throw new Refused("That is the range as it is now.");
                var text = string.Join(", ", blocks);
                return (site with { Ranges = [.. site.Ranges.Where(r => r != old || text != "").Select(r => r == old ? r with { Block = text } : r)] },
                    text == "" ? $"Remove {old.Block} from {name(old.Customer)}" : $"Narrow {old.Block} to {text} for {name(old.Customer)}");
            }
            case "loadAgreements":
            {
                var rows = site.Rows.ToList();
                var done = new List<string>();
                foreach (var id in change.Agreements ?? [])
                {
                    var a = contracts.Agreements.Find(x => x.Id == id) ?? throw new Refused("There is no agreement with that number.");
                    if (!a.Signed) throw new Refused($"Agreement {a.Id} is not signed.");
                    var at = rows.FindIndex(r => r.Agreement == id);
                    if (at >= 0 && Mirrors(rows[at], a)) continue;
                    if (at >= 0) rows[at] = RowFor(a, rows[at].Id) with { ExtraUntil = rows[at].ExtraUntil };
                    else rows.Add(RowFor(a, FreeId("r", rows.Select(r => r.Id))));
                    done.Add($"{name(a.Customer)} until {Say.Day(a.End)}");
                }
                var closed = rows.RemoveAll(r => change.Rows?.Contains(r.Id) == true && !contracts.Agreements.Any(a => a.Id == r.Agreement && a.Signed));
                if (done.Count + closed == 0) throw new Refused("Those access rows already match the agreements.");
                var parts = new List<string>();
                if (done.Count > 0) parts.Add($"Load the signed {(done.Count == 1 ? "agreement" : "agreements")}: {string.Join(", ", done)}");
                if (closed > 0) parts.Add($"Close {Say.Count(closed, "access row")} with no signed agreement");
                return (site with { Rows = rows }, string.Join(". ", parts));
            }
            case "setGrace":
                if (change.Days is not (>= 0 and <= MaxGrace)) throw new Refused($"Grace is a number of days from 0 to {MaxGrace}.");
                if (change.Days == site.GraceDays) throw new Refused($"The grace period already is {Say.Count(site.GraceDays, "day")}.");
                return (site with { GraceDays = change.Days.Value }, $"Change the grace period for every library from {site.GraceDays} to {Say.Count(change.Days.Value, "day")}");
            case "giveTime":
            {
                var row = site.Rows.Find(r => r.Id == change.RowId) ?? throw new Refused("That access row is no longer there.");
                if (change.Until == row.ExtraUntil) throw new Refused("Pick a date first.");
                if (change.Until is { } day && (day <= row.End || day > row.End.AddDays(366))) throw new Refused($"The date has to be within a year after {Say.Day(row.End)}.");
                return (site with { Rows = [.. site.Rows.Select(r => r == row ? r with { ExtraUntil = change.Until } : r)] },
                    change.Until is { } d ? $"Keep {name(row.Customer)} open until {Say.Day(d)}" : $"End the extra time of {name(row.Customer)}");
            }
            case "setPackageRule":
                if (change.Rule is not { } rule || !Enum.IsDefined(rule) || (rule == site.PackageRule && site.Holds.Count == 0)) throw new Refused("The site already works that way.");
                return (site with { PackageRule = rule, Holds = [] },
                    (rule == PackageRule.IssueDate ? "Judge paid years by what the collection held when the issue came out" : "Judge paid years by what the collection holds today")
                    + (site.Holds.Count > 0 ? ", and end the titles held in by hand" : ""));
            case "holdTitles":
            {
                var holds = change.Holds is { Count: > 0 and <= 50 } h && h.All(x => x != null) ? h : throw new Refused("Choose a title to hold.");
                foreach (var hold in holds)
                {
                    var ends = contracts.Packages.Where(m => m.Package == hold.Package && m.Title == hold.Title).ToList();
                    if (ends.Count == 0 || ends.Any(m => m.To is null || m.To >= hold.Until)) throw new Refused("Only a title that has left a collection can be held in it.");
                }
                if (holds.All(site.Holds.Contains)) throw new Refused("Those titles are already held in.");
                return (site with { Holds = [.. site.Holds.Where(o => !holds.Any(n => n.Package == o.Package && n.Title == o.Title)), .. holds] },
                    $"Put {string.Join(", ", holds.Select(x => contracts.Titles.Find(t => t.Id == x.Title)?.Name).Distinct())} back in the collection until {Say.Day(holds.Max(x => x.Until))}");
            }
            case "restore":
            {
                var old = versions.FirstOrDefault(v => v.Number == change.Version) ?? throw new Refused("That version is no longer kept.");
                return (old.Site, $"Go back to version {old.Number}");
            }
            default: throw new Refused("That kind of change is not known.");
        }
    }

    static List<Net> Blocks(List<string>? ranges)
    {
        if (ranges is { Count: > 40 }) throw new Refused("That is more than 40 ranges in one change.");
        return [.. (ranges ?? []).SelectMany(Net.ParseMany).Distinct()];
    }

    static string FreeId(string prefix, IEnumerable<string> taken)
    {
        var used = taken.ToHashSet();
        for (var i = 1; ; i++) if (!used.Contains(prefix + i)) return prefix + i;
    }
}
