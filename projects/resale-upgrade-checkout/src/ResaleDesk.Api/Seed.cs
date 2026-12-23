using System.Text.Json;

namespace ResaleDesk.Api;

public static class Seed
{
    static readonly JsonSerializerOptions Raw = new() { PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower };

    static (string, string, Listing?) Rec<T>(string source, T row, Func<T, Listing?> map) =>
        (source, JsonSerializer.Serialize(row, Raw), map(row));

    public static Intake Inventory()
    {
        var box = new BoxOfficeSeat[]
        {
            new("FLR", "C", 11, 24500), new("FLR", "C", 12, 24500),
            new("101", "D", 7, 14500), new("101", "D", 8, 14500), new("104", "F", 3, 13500),
            new("112", "B", 15, 15500), new("214", "A", 9, 7500), new("220", "E", 2, 6200)
        };
        var fan = new BoxOfficeSeat[] { new("108", "H", 21, 11800), new("220", "C", 6, 5400) };
        var north = new NorthlineRow[]
        {
            new("SEC 101", "d", "7", "132.00", 4),
            new("SEC 115", "G", "4", "119.00", 9),
            new("flr", "F", "2", "289.00", 6),
            new("SEC 218", "B", "14", "48.00", 3),
            new("SEC 104", "J", "9", "99.00", 540),
            new("SEC 122", "A", "1", "call for price", 2)
        };
        var cardinal = new CardinalRow[]
        {
            new(115, 7, 4, 12600, 11),
            new(115, 7, 5, 12600, 11),
            new(218, 2, 15, 5100, 20),
            new(207, 4, 8, 4400, 8),
            new(999, 1, 1, 4000, 5)
        };

        return Feeds.Merge(
            box.Select(r => Rec(Feeds.BoxOffice, r, Feeds.FromBoxOffice))
                .Concat(fan.Select(r => Rec(Feeds.Fan, r, Feeds.FromFan)))
                .Concat(north.Select(r => Rec(Feeds.Northline, r, Feeds.FromNorthline)))
                .Concat(cardinal.Select(r => Rec(Feeds.Cardinal, r, Feeds.FromCardinal))));
    }
}
