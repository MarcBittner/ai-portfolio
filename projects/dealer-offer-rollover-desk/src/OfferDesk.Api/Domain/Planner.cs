using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace OfferDesk.Domain;

/// <summary>Compares what each dealer site shows with what today's bulletin allows, and decides what may go out.</summary>
public static partial class Planner
{
    public const decimal BigMovePercent = 20m;
    public const decimal LargeCashPercent = 15m;

    public static IReadOnlyList<PlanRow> Build(Bulletin b, DateOnly day, IEnumerable<Dealer> dealers, IReadOnlyCollection<Vehicle> vehicles,
        Func<Vehicle, LiveOffer> live, Func<Vehicle, string?> approvedFingerprint)
    {
        var byId = dealers.ToDictionary(d => d.Id);
        var twice = vehicles.Where(v => !v.Gone && v.Vin != "").GroupBy(v => v.Vin).Where(g => g.Count() > 1)
            .ToDictionary(g => g.Key, g => g.ToList());
        var rows = new List<PlanRow>(vehicles.Count);
        foreach (var v in vehicles)
        {
            var now = live(v);
            if (v.Gone)
            {
                if (now.Sheet is not null)
                    rows.Add(new(v, RowState.Gone, LiveError.TooLow, now.Sheet, OfferSheet.CallForPrice, [], false, "", "Not in the dealer's feed any more, still on the site."));
                continue;
            }
            var others = twice.TryGetValue(v.Vin, out var same) ? same.Where(o => o != v).Select(o => $"{byId[o.DealerId].Name}, stock {o.Stock}").ToList() : [];
            rows.Add(Judge(v, byId[v.DealerId], b, day, now, approvedFingerprint(v), others));
        }
        return rows;
    }

    static PlanRow Judge(Vehicle v, Dealer dealer, Bulletin b, DateOnly day, LiveOffer now, string? approved, List<string> others)
    {
        var holds = new List<Hold>();
        var next = OfferSheet.CallForPrice;
        var priced = v.Msrp > 0 && v.Price > 0;
        if (!Vin.IsValid(v.Vin)) holds.Add(new(HoldCode.BadVin, "The VIN fails its check digit, so the model year and trim cannot be trusted.", false));
        if (others.Count > 0) holds.Add(new(HoldCode.TwoDealers, $"The same VIN is also listed by {string.Join(" and ", others)}.", false));
        if (!priced) holds.Add(new(HoldCode.NoPrice, "The feed has no MSRP or no dealer price, so nothing can be calculated.", false));
        else
        {
            var e = Pricing.Evaluate(v, dealer.Region, b, day, explain: false);
            if (e.Sheet.Price <= 0 || e.Sheet.Finance <= 0 || e.Sheet.Lease <= 0)
                holds.Add(new(HoldCode.NoSensibleNumber, "The programs add up to a price or payment of zero or less.", false));
            else
            {
                next = e.Sheet;
                if (v.Price < v.Msrp * b.FloorPercent / 100)
                    holds.Add(new(HoldCode.BelowFloor, $"The dealer price of {Pricing.Money(v.Price)} is under the factory's advertising floor of {Pricing.Money(Math.Ceiling(v.Msrp * b.FloorPercent / 100))} ({b.FloorPercent:0.##}% of MSRP). Running it can cost the dealer its co-op money.", true));
                holds.AddRange(BigMoves(next, now));
                if (now.LastPrice is null && e.LargestCash > v.Msrp * LargeCashPercent / 100)
                    holds.Add(new(HoldCode.LargeCash, $"Factory cash of {Pricing.Money(e.LargestCash)} is over {LargeCashPercent:0}% of MSRP and there is no earlier number to compare with.", true));
            }
        }

        var fingerprint = Fingerprint(next, holds);
        var open = holds.Count > 0 && !(holds.All(h => h.CanApprove) && approved == fingerprint);
        var (error, reason) = Compare(now.Sheet, next);
        if (open)
        {
            var takeDown = (now.Sheet?.HasNumbers ?? false) && error == LiveError.TooLow;
            return new(v, RowState.Held, error, now.Sheet, next, holds, takeDown, fingerprint, holds[0].Why);
        }
        return new(v, error == LiveError.None ? RowState.Right : RowState.Ready, error, now.Sheet, next, holds, false, fingerprint, reason);
    }

    static IEnumerable<Hold> BigMoves(OfferSheet next, LiveOffer now)
    {
        foreach (var (name, old, fresh) in new[] { ("price", now.LastPrice, next.Price), ("finance payment", now.LastFinance, next.Finance), ("lease payment", now.LastLease, next.Lease) })
        {
            if (old is not { } o || fresh is not { } n || o <= 0 || Math.Abs(n - o) * 100m <= BigMovePercent * o) continue;
            yield return new(HoldCode.BigMove, $"The {name} would go from {Pricing.Money(o)} to {Pricing.Money(n)}, {Math.Abs(n - o) * 100m / o:0}% {(n < o ? "down" : "up")}. Look for a typing error in the bulletin or the feed.", true);
        }
    }

    static (LiveError, string) Compare(OfferSheet? live, OfferSheet next)
    {
        if (live is null) return (LiveError.NotShown, "Not on the site yet.");
        if (!live.HasNumbers) return next.HasNumbers ? (LiveError.NotShown, "The site says \"Call for price\".") : (LiveError.None, "");
        var low = new List<string>();
        var high = new List<string>();
        foreach (var (name, old, fresh) in new[] { ("price", live.Price, next.Price), ("finance", live.Finance, next.Finance), ("lease", live.Lease, next.Lease) })
        {
            if (old is { } gone && fresh is null) low.Add($"the {name} offer of {Pricing.Money(gone)} no longer exists");
            else if (old < fresh) low.Add($"{name} is {Pricing.Money(fresh!.Value - old.Value)} too low");
            else if (old > fresh) high.Add($"{name} is {Pricing.Money(old.Value - fresh!.Value)} too high");
            else if (old is null && fresh is not null) high.Add($"the {name} offer is missing");
        }
        if (low.Count + high.Count > 0) return (low.Count > 0 ? LiveError.TooLow : LiveError.TooHigh, $"{Sentence([.. low, .. high])} {Cause(live, next)}");
        return live == next ? (LiveError.None, "") : (LiveError.FinePrint, "Same numbers, but the fine print is out of date.");
    }

    static string Cause(OfferSheet live, OfferSheet next)
    {
        var pairs = new[] { (live.Price, next.Price, live.PriceTerms, next.PriceTerms), (live.Finance, next.Finance, live.FinanceTerms, next.FinanceTerms), (live.Lease, next.Lease, live.LeaseTerms, next.LeaseTerms) }
            .Where(p => p.Item1 != p.Item2).ToList();
        var lost = pairs.SelectMany(p => Cited(p.Item3).Except(Cited(p.Item4))).Distinct().ToList();
        var added = pairs.SelectMany(p => Cited(p.Item4).Except(Cited(p.Item3))).Distinct().Except(lost).ToList();
        if (lost.Count + added.Count == 0) return "Same programs, but an amount, a rate or the dealer price changed.";
        return string.Join(" ", new[] { Says(lost, "no longer count"), Says(added, "now count") }.Where(s => s != ""));
        static string Says(List<string> ids, string what) => ids.Count == 0 ? "" : $"{string.Join(" and ", ids)} {what}{(ids.Count == 1 ? "s" : "")}.";
    }

    static string[] Cited(string terms) => ProgramList().Match(terms) is { Success: true } m ? m.Groups[1].Value.Split(", ") : [];

    [GeneratedRegex(@"Programs (.+?)\. Ends ")]
    private static partial Regex ProgramList();

    static string Sentence(List<string> parts)
    {
        var s = string.Join(", ", parts);
        return char.ToUpperInvariant(s[0]) + s[1..] + ".";
    }

    /// <summary>What the dealer gives away if a buyer holds it to the live number: the worst of the three, over the whole term.</summary>
    public static int Loss(PlanRow r, Bulletin b)
    {
        if (r.Error != LiveError.TooLow || r.Live is null) return 0;
        static int Gap(int? live, int? next, int times) => live < next ? (next.Value - live.Value) * times : 0;
        return Math.Max(Gap(r.Live.Price, r.Next.Price, 1), Math.Max(Gap(r.Live.Finance, r.Next.Finance, b.FinanceTerm), Gap(r.Live.Lease, r.Next.Lease, b.LeaseTerm)));
    }

    static string Fingerprint(OfferSheet sheet, List<Hold> holds)
    {
        if (holds.Count == 0) return "";
        var text = JsonSerializer.Serialize(sheet) + string.Join("|", holds.Select(h => h.Code + h.Why));
        return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(text)))[..16];
    }
}
