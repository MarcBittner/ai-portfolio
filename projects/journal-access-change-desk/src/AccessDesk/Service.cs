namespace AccessDesk;

public record OpenRequest(Desk? Copy);
public record ChangeRequest(string? Stamp, Change? Change, string? Reason);
public record CheckRequest(string? Address, string? Network, string? Title, DateOnly? Issued, DateOnly? Read);

public record Named(string Id, string Name);
public record VersionLine(int Number, DateTime At, string What, string? Reason, int LockedOut, int Leaked);
public record State(string Stamp, int Version, DateOnly From, DateOnly To, int GraceDays, PackageRule PackageRule, Totals Totals, int LibrariesLockedOut,
    int LogLines, int LinesReplayed, List<string> Mismatches, List<Cause> Causes, List<RightRefusal> RightRefusals, int WrongStretches,
    List<VersionLine> Versions, List<Named> Libraries, List<Named> Titles, string Store, Desk Copy);
public record PreviewAnswer(string Stamp, int Version, string What, Totals Before, Totals After, List<Effect> Harms, List<Effect> Gains, bool Blocked, string? Unseen);
public record CheckAnswer(Decision Live, Decision Owed, Verdict Verdict);

public class Conflict(string text) : Exception(text);
public class Gone : Exception;

public sealed class Service(IStore store)
{
    public const int ReasonLength = 15;
    // Two replays at a time, so that one visitor with large tables cannot starve the rest.
    readonly SemaphoreSlim _seats = new(2);

    public async Task<State> Open(Guid id, Desk? copy)
    {
        if (await store.Load(Key(id)) is { } found) return await Show(found.Desk);
        var desk = await Work(() => copy == null ? Desk.From(TableFile.Sample()) : copy.Checked());
        if (await store.Save(Key(id), desk, null)) return await Show(desk);
        return await Show((await Need(id)).Desk);
    }

    public async Task<State> Replace(Guid id, Tables tables)
    {
        var desk = await Work(() => Desk.From(tables));
        for (var attempt = 0; attempt < 5; attempt++)
            if (await store.Save(Key(id), desk, (await store.Load(Key(id)))?.Tag)) return await Show(desk);
        throw new Conflict("Somebody else keeps changing this desk. Try again.");
    }

    public async Task<Tables> Tables(Guid id)
    {
        var (desk, _) = await Need(id);
        return TableFile.Write(desk.Contracts, desk.Site, desk.Log);
    }

    public async Task<PreviewAnswer> Preview(Guid id, ChangeRequest r)
    {
        var (desk, _) = await Current(id, r.Stamp);
        var p = await Work(() => new Replay(desk.Contracts, desk.Log).Try(desk.Site, Needed(r), desk.Versions));
        return new(desk.Stamp, desk.Versions[^1].Number, p.What, p.Before, p.After, p.Harms, p.Gains, p.Blocked, p.Unseen);
    }

    /// <summary>The preview is worked out again here. What the browser says about it is not trusted.</summary>
    public async Task<State> Publish(Guid id, ChangeRequest r)
    {
        var (desk, tag) = await Current(id, r.Stamp);
        var p = await Work(() => new Replay(desk.Contracts, desk.Log).Try(desk.Site, Needed(r), desk.Versions));
        var reason = r.Reason?.Trim();
        if (p.Blocked && !(reason?.Length >= ReasonLength)) throw new Refused($"This change does harm. To publish it anyway, write why, in at least {ReasonLength} characters.");
        if (reason?.Length > 400) throw new Refused("Keep the reason under 400 characters.");
        var next = desk.Publish(p, p.Blocked ? reason : null);
        if (!await store.Save(Key(id), next, tag)) throw Overtaken((await Need(id)).Desk);
        return await Show(next);
    }

    public async Task<CheckAnswer> Check(Guid id, CheckRequest r)
    {
        var (desk, _) = await Need(id);
        if (desk.Contracts.Titles.All(t => t.Id != r.Title)) throw new Refused("Choose a title.");
        if (r.Issued is not { } issued || r.Read is not { } read) throw new Refused("Fill in both dates.");
        if (issued > read) throw new Refused("The issue came out after it was read.");
        if (r.Network?.Length > 120) throw new Refused("The network name is too long.");
        var address = Net.Address(r.Address ?? "").ToString().Split('/')[0];
        var j = new Replay(desk.Contracts, desk.Log).Judge(desk.Site, desk.Site, new(read, address, r.Network?.Trim() ?? "", r.Title!, issued, false, false, 1));
        return new(j.Live, j.Owed, j.Verdict);
    }

    static string Key(Guid id) => id.ToString("N");
    static Change Needed(ChangeRequest r) => r.Change ?? throw new Refused("Choose a change first.");
    async Task<(Desk Desk, string Tag)> Need(Guid id) => await store.Load(Key(id)) ?? throw new Gone();

    async Task<(Desk Desk, string Tag)> Current(Guid id, string? stamp)
    {
        var found = await Need(id);
        return found.Desk.Stamp == stamp ? found : throw Overtaken(found.Desk);
    }

    static Conflict Overtaken(Desk now) =>
        new($"Version {now.Versions[^1].Number} was published in the meantime: {now.Versions[^1].What}. Your change was not published. The desk now shows the new version, so preview it again.");

    async Task<T> Work<T>(Func<T> work)
    {
        await _seats.WaitAsync();
        try { return await Task.Run(work); }
        finally { _seats.Release(); }
    }

    Task<State> Show(Desk desk) => Work(() =>
    {
        var replay = new Replay(desk.Contracts, desk.Log);
        var all = replay.All(desk.Site);
        var diagnosis = new Diagnosis(replay, desk.Site);
        // The log was recorded under the first version, so that is the one the replay has to reproduce.
        var first = desk.Versions[0].Site;
        var wrong = desk.Log.Where(r => replay.Rules.Live(first, r.Date, r.Address, r.Title, r.Issued, r.Free).Open != r.Open).ToList();
        return new State(desk.Stamp, desk.Versions[^1].Number, desk.Log.Min(r => r.Date), replay.Today, desk.Site.GraceDays, desk.Site.PackageRule, Replay.Sum(all),
            all.Where(j => j.Verdict == Verdict.LockedOut).SelectMany(j => j.Owed.Customers).Distinct().Count(),
            desk.Log.Count, desk.Log.Count - wrong.Count,
            [.. wrong.Take(5).Select(r => $"{Say.Day(r.Date)}, {r.Address}, {replay.Rules.TitleName(r.Title)}: the site logged {(r.Open ? "open" : "refused")}, the replay says {(r.Open ? "refused" : "open")}")],
            diagnosis.Causes(all), diagnosis.RightRefusals(all), replay.Silent(null, desk.Site).Count,
            [.. desk.Versions.Select(v => new VersionLine(v.Number, v.At, v.What, v.Reason, v.LockedOut, v.Leaked))],
            [.. desk.Contracts.Customers.Select(c => new Named(c.Id, c.Name))], [.. desk.Contracts.Titles.Select(t => new Named(t.Id, t.Name))], store.Name, desk);
    });
}
