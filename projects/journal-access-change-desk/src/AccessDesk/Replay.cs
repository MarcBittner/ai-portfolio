namespace AccessDesk;

public record Totals(int LockedOut, int Leaked, int Unproven, int RightlyOpen, int RightlyRefused);
public record Effect(string Kind, string Who, string What, string Why, int Reads);
public record Preview(string What, Totals Before, Totals After, List<Effect> Harms, List<Effect> Gains, bool Blocked, string? Unseen, Site Site);
/// <summary>A stretch of issue dates that a change makes wrong for one library and title, whether or not anybody read them yet.</summary>
public record Span(string Customer, string Title, DateOnly From, DateOnly To, bool Leak);
public record Judged(Read Read, Decision Live, Decision Owed, Verdict Verdict);

/// <summary>Runs the logged week through the site as it is and as it would be, and compares both with the agreements.</summary>
public sealed class Replay(Contracts contracts, List<Read> log)
{
    public Rules Rules { get; } = new(contracts);
    public DateOnly Today { get; } = log.Count == 0 ? default : log.Max(r => r.Date);
    public List<Read> Log => log;

    public Judged Judge(Site site, Site vouching, Read r)
    {
        var live = Rules.Live(site, r.Date, r.Address, r.Title, r.Issued, r.Free);
        var owed = Rules.Owed(vouching, r.Date, r.Address, r.Network, r.Title, r.Issued, r.Free);
        var unproven = live.Open && !owed.Open && r.Network == "" && owed.Customers.Count == 0;
        return new(r, live, owed, unproven ? Verdict.Unproven : (live.Open, owed.Open) switch
        {
            (true, true) => Verdict.RightlyOpen, (false, false) => Verdict.RightlyRefused, (false, true) => Verdict.LockedOut, _ => Verdict.Leaked,
        });
    }

    public List<Judged> All(Site site, Site? vouching = null) => [.. log.Select(r => Judge(site, vouching ?? site, r))];

    public static Totals Sum(List<Judged> all)
    {
        int Of(Verdict v) => all.Where(j => j.Verdict == v).Sum(j => j.Read.Count);
        return new(Of(Verdict.LockedOut), Of(Verdict.Leaked), Of(Verdict.Unproven), Of(Verdict.RightlyOpen), Of(Verdict.RightlyRefused));
    }

    public Totals Count(Site site, Site? vouching = null) => Sum(All(site, vouching));

    public Preview Try(Site before, Change change, IReadOnlyList<Version> versions)
    {
        var (after, what) = Changes.Apply(contracts, before, change, versions);
        // The published site vouches for unnamed addresses in both runs. Otherwise a new range would vouch for itself.
        var (was, now) = (All(before), All(after, before));
        var moved = was.Zip(now).Where(p => p.First.Verdict != p.Second.Verdict).ToList();

        var harms = new List<Effect>();
        void Logged(Verdict verdict, string kind, Func<Judged, string> who, Func<Judged, string> why) => harms.AddRange(moved
            .Where(p => p.Second.Verdict == verdict).GroupBy(p => (Who: who(p.Second), Title: p.Second.Read.Title))
            .Select(g => new Effect(kind, g.Key.Who, Rules.TitleName(g.Key.Title), why(g.First().Second), g.Sum(p => p.Second.Read.Count))).OrderByDescending(e => e.Reads));
        Logged(Verdict.Leaked, "newLeak", Reader, j => j.Owed.Steps[^1].Say);
        Logged(Verdict.LockedOut, "newLockout", Reader, j => j.Live.Steps[^1].Say + Advice(before, after, j.Owed.LineId));
        Logged(Verdict.Unproven, "unproven", j => j.Read.Address, _ => "The log does not say who owns this network.");

        harms.AddRange(Overlaps(before, after));
        var seen = moved.Where(p => p.Second.Verdict is Verdict.Leaked or Verdict.LockedOut)
            .SelectMany(p => p.Second.Owed.Customers.Select(c => (c, p.Second.Read.Title, p.Second.Verdict == Verdict.Leaked))).ToHashSet();
        harms.AddRange(Silent(before, after).Where(s => !seen.Contains((s.Customer, s.Title, s.Leak))).GroupBy(s => (s.Customer, s.Leak, s.From, s.To))
            .Select(g => new Effect(g.Key.Leak ? "silentLeak" : "silentLockout", Rules.CustomerName(g.Key.Customer),
                $"{string.Join(", ", g.Select(s => Rules.TitleName(s.Title)))}: issues of {(g.Key.From == DateOnly.MinValue ? "any date" : Say.Day(g.Key.From))} to {Say.Day(g.Key.To)}",
                g.Key.Leak ? "No signed agreement covers these issues." : "The agreement covers these issues." + Advice(before, after, Rules.Owed([g.Key.Customer], Today, g.First().Title, g.Key.From).LineId), 0)));

        var gains = moved.Where(p => p.Second.Verdict is Verdict.RightlyOpen or Verdict.RightlyRefused)
            .GroupBy(p => (Who: Reader(p.Second), Kind: p.Second.Verdict == Verdict.RightlyOpen ? "letIn" : "shutOut"))
            .Select(g => new Effect(g.Key.Kind, g.Key.Who, string.Join(", ", g.Select(p => Rules.TitleName(p.Second.Read.Title)).Distinct()), "", g.Sum(p => p.Second.Read.Count)))
            .OrderByDescending(e => e.Reads).ToList();
        return new(what, Sum(was), Sum(now), harms, gains, harms.Count > 0, Unseen(before, after), after);
    }

    public string Reader(Judged j) => j.Owed.Customers.Count > 0 ? string.Join(", ", j.Owed.Customers.Select(Rules.CustomerName)) : j.Read.Network != "" ? j.Read.Network : j.Read.Address;

    /// <summary>A change can be right and only come too early, because a signed agreement is not loaded yet. Or the change itself takes a loaded one away.</summary>
    string Advice(Site before, Site after, string? agreement)
    {
        if (contracts.Agreements.Find(a => a.Id == agreement) is not { } a) return "";
        bool LoadedIn(Site s) => s.Rows.Any(r => r.Agreement == a.Id && Changes.Mirrors(r, a));
        return LoadedIn(after) ? "" : LoadedIn(before) ? $" This change takes signed agreement {a.Id} off the site." : $" Load signed agreement {a.Id} first, then try this again.";
    }

    static List<(Net Block, string Customer)> Blocks(Site s) => [.. s.Ranges.SelectMany(r => Net.ParseMany(r.Block).Select(b => (b, r.Customer)))];

    static List<(Net Block, string Customer)> Added(Site before, Site after)
    {
        var old = Blocks(before);
        return [.. Blocks(after).Where(a => !old.Any(o => o.Customer == a.Customer && o.Block.Contains(a.Block)))];
    }

    IEnumerable<Effect> Overlaps(Site before, Site after) =>
        from added in Added(before, after)
        from other in Blocks(after)
        where other.Customer != added.Customer && other.Block.Overlaps(added.Block)
        select new Effect("overlap", Rules.CustomerName(other.Customer), $"{added.Block} overlaps {other.Block}",
            $"Readers there would count as both {Rules.CustomerName(other.Customer)} and {Rules.CustomerName(added.Customer)}.", 0);

    string? Unseen(Site before, Site after)
    {
        var added = Added(before, after);
        var closed = Added(after, before);
        if (added.Count == 0 && closed.Count > 0) return "The log only shows addresses somebody used this week. Ask the library to confirm that it has left the part you close.";
        if (added.Count == 0) return null;
        var size = added.Sum(a => a.Block.Size);
        var used = log.Select(r => Net.Address(r.Address)).Distinct().Count(a => added.Any(b => b.Block.Contains(a)));
        var addresses = size < 1e7 ? Say.Count((int)size, "address", "addresses") : "an IPv6 block";
        return $"The new range holds {addresses}. The log saw {used} of them. Who sits on the rest is for the library to confirm.";
    }

    /// <summary>Every library, every title, every stretch of issue dates, read on the last day of the log. Without a site before, all wrong answers count, not only new ones.</summary>
    public List<Span> Silent(Site? before, Site after)
    {
        var spans = new List<Span>();
        foreach (var customer in contracts.Customers)
        foreach (var title in contracts.Titles)
        {
            List<string> who = [customer.Id];
            var days = Rules.TurningPoints(customer.Id, title.Id, Today, before == null ? [after] : [before, after]).ToList();
            Span? open = null;
            for (var i = 0; i < days.Count; i++)
            {
                var live = Rules.Live(after, who, Today, title.Id, days[i]).Open;
                var wrong = (before == null || live != Rules.Live(before, who, Today, title.Id, days[i]).Open) && live != Rules.Owed(who, Today, title.Id, days[i]).Open;
                var to = i + 1 < days.Count ? days[i + 1].AddDays(-1) : Today;
                if (wrong && open?.Leak == live) open = open with { To = to };
                else
                {
                    if (open != null) spans.Add(open);
                    open = wrong ? new(customer.Id, title.Id, days[i], to, live) : null;
                }
            }
            if (open != null) spans.Add(open);
        }
        return spans;
    }
}
