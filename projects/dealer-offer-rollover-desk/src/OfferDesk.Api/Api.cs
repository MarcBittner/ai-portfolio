using OfferDesk.Domain;

namespace OfferDesk;

public static class Api
{
    public sealed record PublishBody(long Version, bool TakeDown, string? Dealer);
    public sealed record TextBody(string? Text, long Version, string? Dealer, bool ConfirmDrop);
    public sealed record DateBody(DateOnly Date, long Version);
    public sealed record OfferBody(string Dealer, string Stock, long Version, string? Vin, decimal? Msrp, decimal? Price, string? Reason);
    public sealed record ModeBody(string Mode);

    public static void Map(WebApplication app)
    {
        app.MapPost("/api/desks", async (DeskStore store) => new { id = await store.Create() });
        var api = app.MapGroup("/api/desk/{desk}");

        api.MapGet("", async (string desk, DeskStore store) =>
        {
            var s = await store.Load(desk);
            var rows = s.Plan();
            return new
            {
                s.Head.Version, s.Head.Revision, s.Head.AdDate, NewRevision = s.Head.Incoming != "", s.Bulletin.FinanceTerm, s.Bulletin.LeaseTerm,
                Dealers = s.Dealers.Select(d => new { d.Id, d.Name, d.City, d.Region, d.Mode, d.LastResult }),
                Rows = rows.Select(r => Row(r, s.OpenJobs, s.Bulletin)),
                Events = (await store.Events(desk)).Select(e => new { e.At, e.Text }),
            };
        });

        api.MapGet("/offer", async (string desk, string dealer, string stock, DeskStore store) =>
        {
            var s = await store.Load(desk);
            var v = DeskStore.Find(s, dealer, stock);
            var row = s.Plan().FirstOrDefault(r => r.Vehicle == v);
            var priced = v is { Msrp: > 0, Price: > 0, Gone: false };
            return new
            {
                Vehicle = v,
                Deals = priced ? Pricing.Evaluate(v, DeskStore.Find(s, dealer).Region, s.Bulletin, s.Head.AdDate).Deals : [],
                Live = row?.Live, Next = row?.Next,
                Approval = row is not null && s.Approvals.TryGetValue((dealer, stock), out var a) && a.Fingerprint == row.Fingerprint ? a.Reason : null,
            };
        });

        api.MapGet("/site", async (string desk, string dealer, string stock, DeskStore store, SiteClient sites) =>
        {
            DeskStore.Find(await store.Load(desk), dealer, stock);
            var all = await sites.Read(desk, dealer) ?? throw new DeskProblem(424, "site_down", "The dealer site does not answer.");
            var o = all.FirstOrDefault(x => x.Stock == stock);
            return new { o?.Sheet, Version = o?.Version ?? 0, Writes = o?.Writes ?? 0 };
        });

        api.MapPost("/reset", async (string desk, DeskStore store) => { await store.Reset(desk); return new { ok = true }; });
        api.MapPost("/publish", (string desk, PublishBody b, DeskStore store) => store.Publish(desk, b.Version, b.TakeDown, b.Dealer));
        api.MapPost("/dealers/{dealer}/finish", (string desk, string dealer, DeskStore store) => store.Finish(desk, dealer));
        api.MapPut("/dealers/{dealer}/mode", async (string desk, string dealer, ModeBody b, DeskStore store) => { await store.SetSite(desk, dealer, b.Mode); return new { ok = true }; });
        api.MapPut("/date", (string desk, DateBody b, DeskStore store) => store.SetDate(desk, b.Version, b.Date));
        api.MapPost("/approve", (string desk, OfferBody b, DeskStore store) => store.Approve(desk, b.Version, b.Dealer, b.Stock, b.Reason ?? ""));
        api.MapPost("/keep", (string desk, OfferBody b, DeskStore store) => store.KeepAt(desk, b.Version, b.Dealer, b.Stock));
        api.MapPut("/vehicle", (string desk, OfferBody b, DeskStore store) => store.Correct(desk, b.Version, b.Dealer, b.Stock, b.Vin ?? "", b.Msrp ?? 0, b.Price ?? 0));

        api.MapGet("/bulletin", async (string desk, DeskStore store) =>
        {
            var s = await store.Load(desk);
            return new { Current = s.Head.Bulletin, s.Head.Incoming, s.Head.Revision };
        });
        api.MapPost("/bulletin/preview", async (string desk, TextBody b, DeskStore store) =>
        {
            var next = DeskStore.ParseBulletin(b.Text);
            var s = await store.Load(desk);
            return new { Programs = ProgramChanges(s.Bulletin, next), Effect = Effect(s.Plan(), s.Plan(next), next) };
        });
        api.MapPost("/bulletin", (string desk, TextBody b, DeskStore store) => store.ApplyBulletin(desk, b.Version, b.Text ?? ""));

        api.MapGet("/feed", async (string desk, string dealer, DeskStore store) =>
        {
            var s = await store.Load(desk);
            DeskStore.Find(s, dealer);
            static string Cell(object x) => Convert.ToString(x, System.Globalization.CultureInfo.InvariantCulture) is var t && t!.IndexOfAny([',', '"']) >= 0 ? $"\"{t.Replace("\"", "\"\"")}\"" : t!;
            static string Amount(decimal x) => x == 0 ? "" : x.ToString("0.##", System.Globalization.CultureInfo.InvariantCulture);
            var lines = s.Vehicles.Where(v => v.DealerId == dealer && !v.Gone).Select(v => string.Join(",", Cell(v.Stock), Cell(v.Vin), v.Year, Cell(v.Model), Cell(v.Trim), Amount(v.Msrp), Amount(v.Price)));
            return new { Text = "stock,vin,year,model,trim,msrp,price\n" + string.Join("\n", lines) + "\n" };
        });
        api.MapPost("/feed/preview", async (string desk, TextBody b, DeskStore store) =>
        {
            var s = await store.Load(desk);
            var m = DeskStore.MergeFeed(s, b.Dealer ?? "", b.Text);
            return new { m.Added, m.Changed, m.Dropped, m.Before, CutOff = DeskStore.LooksCutOff(m.Dropped, m.Before), Effect = Effect(s.Plan(), s.Plan(vehicles: m.Next), s.Bulletin) };
        });
        api.MapPost("/feed", (string desk, TextBody b, DeskStore store) => store.ApplyFeed(desk, b.Version, b.Dealer ?? "", b.Text, b.ConfirmDrop));
    }

    static object Row(PlanRow r, IReadOnlyDictionary<(string, string), string> jobs, Bulletin b) => new
    {
        Dealer = r.Vehicle.DealerId, r.Vehicle.Stock, r.Vehicle.Vin, r.Vehicle.Year, r.Vehicle.Model, r.Vehicle.Trim, r.State, r.Error,
        Live = Numbers(r.Live), Next = Numbers(r.Next), r.Holds, r.TakeDown, r.Reason,
        Loss = Planner.Loss(r, b), Job = jobs.GetValueOrDefault((r.Vehicle.DealerId, r.Vehicle.Stock)),
    };

    static object? Numbers(OfferSheet? s) => s is null ? null : new { s.Price, s.Finance, s.Lease };

    static object Effect(IReadOnlyList<PlanRow> before, IReadOnlyList<PlanRow> after, Bulletin b)
    {
        var old = before.ToDictionary(r => (r.Vehicle.DealerId, r.Vehicle.Stock));
        var changed = after.Where(r => !old.TryGetValue((r.Vehicle.DealerId, r.Vehicle.Stock), out var o) || o.State != r.State || o.Next != r.Next).ToList();
        bool WasHeld(PlanRow r) => old.TryGetValue((r.Vehicle.DealerId, r.Vehicle.Stock), out var o) && o.State == RowState.Held;
        return new
        {
            Changed = changed.Count,
            HoldsCleared = changed.Count(r => WasHeld(r) && r.State != RowState.Held),
            HoldsAdded = changed.Count(r => !WasHeld(r) && r.State == RowState.Held),
            TooLow = after.Count(r => r.Error == LiveError.TooLow && r.State != RowState.Gone),
            Rows = changed.Take(25).Select(r => new
            {
                Dealer = r.Vehicle.DealerId, r.Vehicle.Stock, r.Vehicle.Model, r.Vehicle.Trim, r.State,
                Before = old.TryGetValue((r.Vehicle.DealerId, r.Vehicle.Stock), out var o) ? Numbers(o.Next) : null, After = Numbers(r.Next),
                Why = r.Holds.FirstOrDefault()?.Why ?? r.Reason, Loss = Planner.Loss(r, b),
            }),
        };
    }

    static IEnumerable<object> ProgramChanges(Bulletin a, Bulletin b)
    {
        static string Text(Incentive p) => string.Join(", ", new[]
        {
            Pricing.Describe(p), $"{string.Join("/", p.Models)} {string.Join("/", p.Years)}", $"trims {string.Join("/", p.Trims)}", $"regions {string.Join("/", p.Regions)}",
            $"{p.Starts:yyyy-MM-dd} to {p.Ends:yyyy-MM-dd}", p.Condition, p.NotWith.Count == 0 ? "" : $"not with {string.Join("/", p.NotWith)}",
        }.Where(x => x != ""));
        if ((a.FloorPercent, a.StandardApr, a.FinanceTerm, a.LeaseTerm) != (b.FloorPercent, b.StandardApr, b.FinanceTerm, b.LeaseTerm))
            yield return new { Id = "Settings", Before = $"floor {a.FloorPercent:0.##}, standard {a.StandardApr:0.##}%, {a.FinanceTerm}/{a.LeaseTerm} months", After = $"floor {b.FloorPercent:0.##}, standard {b.StandardApr:0.##}%, {b.FinanceTerm}/{b.LeaseTerm} months" };
        var before = a.Programs.ToDictionary(p => p.Id);
        var after = b.Programs.ToDictionary(p => p.Id);
        foreach (var id in before.Keys.Union(after.Keys).Order(StringComparer.Ordinal))
        {
            var x = before.TryGetValue(id, out var p) ? Text(p) : "";
            var y = after.TryGetValue(id, out var q) ? Text(q) : "";
            if (x != y) yield return new { Id = id, Before = x, After = y };
        }
    }
}
