using System.Globalization;

namespace ResaleDesk.Api;

public record Listing(string Id, string Source, string SeatKey, string Zone, string Section, string Row, int Seat, long PriceCents, int AgeSeconds);

public record Rejected(string Source, string Raw, string Reason);

public record Intake(List<Listing> Listings, List<Rejected> Rejected);

public record BoxOfficeSeat(string Section, string Row, int Seat, long PriceCents);
public record NorthlineRow(string Sec, string Rw, string St, string PriceUsd, int AgeS);
public record CardinalRow(int Block, int RowNumber, int SeatNumber, long AmountCents, int UpdatedSecondsAgo);

public static class Feeds
{
    public const string BoxOffice = "Box office";
    public const string Northline = "Northline resale";
    public const string Cardinal = "Cardinal Seats";
    public const string Fan = "Fan resale";
    public const int StaleAfterSeconds = 60;

    public static string? ZoneOf(string section) => section switch
    {
        "FLR" => "Floor",
        _ when section.Length == 3 && section[0] == '1' => "Lower bowl",
        _ when section.Length == 3 && section[0] == '2' => "Upper bowl",
        _ => null
    };

    static Listing? Make(string source, string section, string row, int seat, long cents, int age)
    {
        var zone = ZoneOf(section);
        if (zone is null || seat <= 0 || cents <= 0) return null;
        var key = $"{section}-{row}-{seat}";
        return new Listing($"{source[..1].ToLowerInvariant()}{source.Length}-{key}", source, key, zone, section, row, seat, cents, age);
    }

    public static Listing? FromBoxOffice(BoxOfficeSeat s) => Make(BoxOffice, s.Section, s.Row, s.Seat, s.PriceCents, 0);

    public static Listing? FromFan(BoxOfficeSeat s) => Make(Fan, s.Section, s.Row, s.Seat, s.PriceCents, 0);

    public static Listing? FromNorthline(NorthlineRow r)
    {
        var section = r.Sec.Replace("SEC", "", StringComparison.OrdinalIgnoreCase).Trim().ToUpperInvariant();
        if (!int.TryParse(r.St, out var seat)) return null;
        if (!decimal.TryParse(r.PriceUsd, NumberStyles.Number, CultureInfo.InvariantCulture, out var usd)) return null;
        return Make(Northline, section, r.Rw.Trim().ToUpperInvariant(), seat, (long)Math.Round(usd * 100), r.AgeS);
    }

    public static Listing? FromCardinal(CardinalRow r)
    {
        if (r.RowNumber is < 1 or > 26) return null;
        return Make(Cardinal, r.Block.ToString(CultureInfo.InvariantCulture), ((char)('A' + r.RowNumber - 1)).ToString(),
            r.SeatNumber, r.AmountCents, r.UpdatedSecondsAgo);
    }

    /// <summary>One sellable listing per physical seat: stale and unreadable records drop out, the box office wins a tie, otherwise the lowest price.</summary>
    public static Intake Merge(IEnumerable<(string Source, string Raw, Listing? Listing)> records)
    {
        var rejected = new List<Rejected>();
        var fresh = new List<(string Raw, Listing L)>();
        foreach (var (source, raw, listing) in records)
        {
            if (listing is null) rejected.Add(new(source, raw, "Unreadable seat or price"));
            else if (listing.AgeSeconds > StaleAfterSeconds)
                rejected.Add(new(source, raw, $"Stale: last update {listing.AgeSeconds}s ago"));
            else fresh.Add((raw, listing));
        }

        var winners = new List<Listing>();
        foreach (var group in fresh.GroupBy(x => x.L.SeatKey))
        {
            var ranked = group.OrderBy(x => x.L.Source == BoxOffice ? 0 : 1).ThenBy(x => x.L.PriceCents).ToList();
            winners.Add(ranked[0].L);
            rejected.AddRange(ranked.Skip(1).Select(x =>
                new Rejected(x.L.Source, x.Raw, $"Same seat already listed by {ranked[0].L.Source}")));
        }

        return new(winners.OrderBy(l => l.PriceCents).ThenBy(l => l.SeatKey).ToList(), rejected);
    }
}
