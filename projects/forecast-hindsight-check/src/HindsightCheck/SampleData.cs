using System.Text.Json;
using Npgsql;

namespace HindsightCheck;

public sealed record Station(string Id, string Name, double Lat, double Lon);
public sealed record DeliveryInfo(string Id, string Title, string What, bool Forecast);
public sealed record Reading(DateTime Valid, double Value);
public sealed record ReadingFile(string Station, string Variable, Reading[] Readings);

/// <summary>Invented weather, runs and arrival times. The same on every start.</summary>
public static class SampleData
{
    public static readonly DateTime FirstRun = new(2026, 2, 25, 0, 0, 0, DateTimeKind.Utc);
    public static readonly DateTime FirstDecisionDay = FirstRun.AddDays(1);
    public const int DecisionDays = 14;
    public static readonly DateTime Now = new(2026, 3, 13, 12, 0, 0, DateTimeKind.Utc);

    public static readonly Station[] Stations =
    [
        new("elk-fork", "Elk Fork wind farm", 41.79, -96.46),
        new("plum-ridge", "Plum Ridge airfield", 42.55, -95.71),
        new("dry-creek", "Dry Creek mesonet mast", 41.22, -97.78),
        new("stone-mill", "Stone Mill substation", 42.03, -95.28),
    ];

    public static readonly DeliveryInfo[] Deliveries =
    [
        new("backfill", "5 Mar 06Z run, all hours", "Lost in a feed outage. The source has now sent its archive copy, with the original release time.", true),
        new("reissue", "7 Mar 06Z run, hours 19-48, corrected", "The source found bad boundary data and issued these hours again.", true),
        new("kelvin", "13 Mar 06Z run, hours 0-18", "The newest run, straight from the feed.", true),
        new("sensor", "Elk Fork wind readings, 9 Mar 05Z-12Z", "The mast was iced up and reported 0.0. The technician sent the logger's values.", false),
    ];

    static readonly DateTime Lost = FirstRun.AddDays(8).AddHours(6);
    static readonly DateTime Reissued = FirstRun.AddDays(10).AddHours(6);
    static readonly DateTime Newest = FirstRun.AddDays(16).AddHours(6);
    static readonly DateTime LateAtSource = FirstRun.AddDays(6);
    static readonly DateTime StuckInQueue = FirstRun.AddDays(3).AddHours(6);
    static readonly DateTime IceStart = FirstRun.AddDays(12).AddHours(5);

    static double Truth(string variable, DateTime at, double lat, double lon)
    {
        double t = (at - FirstRun).TotalHours, x = lon - Grid.West, y = lat - Grid.South;
        return variable == Variables.Wind
            ? Math.Max(0.4, 8.6 + 3.1 * Math.Sin(t / 14.3 - x) + 1.7 * Math.Sin(t * Math.PI / 12 + 1) + 1.1 * Math.Sin(t / 5.9 + y))
            : 4 + 5.5 * Math.Sin((t - 9) * Math.PI / 12) + 4 * Math.Sin(t / 23.9 + y) - 1.5 * y;
    }

    /// <summary>Some days are hard for every run, so the misses of neighbouring runs lean the same way.</summary>
    static double Difficulty(DateTime valid, double turn)
    {
        var t = (valid - FirstRun).TotalHours;
        return 0.9 * Math.Sin(t / 19.0 + turn) + 0.7 * Math.Sin(t / 7.7 + 2 * turn);
    }

    public static Block Run(DateTime init, int leadMin, int leadMax, DateTime? published, double windShift = 0, double tempShift = 0)
    {
        var rnd = new Random((int)(init - FirstRun).TotalHours + 77);
        double Normal() => Math.Sqrt(-2 * Math.Log(1 - rnd.NextDouble())) * Math.Cos(2 * Math.PI * rnd.NextDouble());
        double wind = 0.25 * Normal(), temp = 0.25 * Normal(), phase = rnd.NextDouble() * 6;
        var b = new Block(init, leadMin, leadMax, published, new float[(leadMax - leadMin + 1) * Grid.Cells], new float[(leadMax - leadMin + 1) * Grid.Cells]);
        for (var lead = leadMin; lead <= leadMax; lead++)
        {
            var grow = 0.25 + 1.1 * Math.Pow(lead / 24.0, 1.6);
            double windMiss = grow * (Difficulty(init.AddHours(lead), 1) + wind), tempMiss = grow * (Difficulty(init.AddHours(lead), 4) + temp);
            for (var cell = 0; cell < Grid.Cells; cell++)
            {
                var (lat, lon) = Grid.Centre(cell);
                var wave = 1 + 0.2 * Math.Sin(lead / 7.0 + phase + lon + lat);
                var i = b.Index(lead, cell);
                b.Wind[i] = (float)Math.Round(Math.Max(0, Truth(Variables.Wind, init.AddHours(lead), lat, lon) + windMiss * wave + windShift), 2);
                b.Temp[i] = (float)Math.Round(Truth(Variables.Temp, init.AddHours(lead), lat, lon) + tempMiss * wave + tempShift, 2);
            }
        }
        return b;
    }

    static (DateTime Published, DateTime Received) Arrival(DateTime init, bool firstHalf)
    {
        var rnd = new Random((int)(init - FirstRun).TotalHours * 2 + (firstHalf ? 0 : 1));
        var published = init.AddMinutes(firstHalf ? 100 + rnd.Next(25) : 160 + rnd.Next(50));
        var received = published.AddMinutes(3 + rnd.Next(6));
        if (!firstHalf && init == LateAtSource) (published, received) = (init.AddMinutes(634), init.AddMinutes(640));
        if (!firstHalf && init == StuckInQueue) (published, received) = (init.AddMinutes(165), init.AddMinutes(525));
        return (published, received);
    }

    public static async Task Seed(NpgsqlDataSource source, Lake lake)
    {
        lake.Clear();
        await using var db = await source.OpenConnectionAsync();
        await db.Run("insert into platform values ($1)", Now);
        foreach (var s in Stations)
            await db.Run("insert into station values ($1, $2, st_makepoint($3, $4)::geography)", s.Id, s.Name, s.Lon, s.Lat);
        for (var cell = 0; cell < Grid.Cells; cell++)
            await db.Run("insert into grid_cell values ($1, $2, st_makepoint($3, $4)::geography)",
                cell, Grid.Tile(cell), Grid.Centre(cell).Lon, Grid.Centre(cell).Lat);
        for (var i = 0; i < Deliveries.Length; i++)
            await db.Run("insert into delivery (id, ord) values ($1, $2)", Deliveries[i].Id, i);

        var adds = new List<object>();
        for (var init = FirstRun; init < Newest; init = init.AddHours(6))
        {
            if (init == Lost) continue;
            foreach (var firstHalf in new[] { true, false })
            {
                var (published, received) = Arrival(init, firstHalf);
                var block = firstHalf ? Run(init, 0, 18, published) : Run(init, 19, 48, published);
                adds.Add(await Catalog.Store(db, lake, block, received, $"{init:O}-{firstHalf}", "feed"));
            }
        }
        await DeltaLog.Append(db, "WRITE", Now, DeltaLog.Header(Now).Concat(adds));

        await WriteReadings(db);
        await WriteLanding(lake);
        await DeltaLog.Copy(source, lake);
    }

    static double Observed(Station s, string variable, DateTime at)
    {
        var rnd = new Random(HashCode(s.Id + variable) + (int)(at - FirstRun).TotalHours);
        return Math.Round(Math.Max(variable == Variables.Wind ? 0 : -50, Truth(variable, at, s.Lat, s.Lon) + rnd.NextDouble() * 0.6 - 0.3), 1);
    }

    static int HashCode(string s) => s.Aggregate(7, (h, c) => unchecked(h * 31 + c) & 0xffffff);

    static async Task WriteReadings(NpgsqlConnection db)
    {
        await using var copy = await db.BeginBinaryImportAsync(
            "copy observation (station, variable, valid_time, revision, value, received_at, origin) from stdin (format binary)");
        foreach (var s in Stations)
            foreach (var variable in new[] { Variables.Wind, Variables.Temp })
                for (var at = FirstRun; at < Now; at = at.AddHours(1))
                {
                    var iced = s.Id == "elk-fork" && variable == Variables.Wind && at >= IceStart && at < IceStart.AddHours(8);
                    await copy.StartRowAsync();
                    await copy.WriteAsync(s.Id);
                    await copy.WriteAsync(variable);
                    await copy.WriteAsync(at);
                    await copy.WriteAsync(1);
                    await copy.WriteAsync(iced ? 0.0 : Observed(s, variable, at));
                    await copy.WriteAsync(at.AddMinutes(8));
                    await copy.WriteAsync("feed");
                }
        await copy.CompleteAsync();
    }

    static async Task WriteLanding(Lake lake)
    {
        async Task Put(string id, Block b) =>
            await File.WriteAllBytesAsync(Path.Combine(lake.Landing, id + ".parquet"), await Lake.Encode(b, 0, b.PublishedAt!.Value));
        await Put("backfill", Run(Lost, 0, 48, Lost.AddMinutes(172)));
        await Put("reissue", Run(Reissued, 19, 48, Reissued.AddHours(9), windShift: 1.1, tempShift: 0.8));
        await Put("kelvin", Run(Newest, 0, 18, Newest.AddMinutes(118), tempShift: 273.15));
        var readings = Enumerable.Range(0, 8).Select(h => IceStart.AddHours(h))
            .Select(at => new Reading(at, Observed(Stations[0], Variables.Wind, at))).ToArray();
        await File.WriteAllTextAsync(Path.Combine(lake.Landing, "sensor.json"),
            JsonSerializer.Serialize(new ReadingFile("elk-fork", Variables.Wind, readings)));
    }
}
