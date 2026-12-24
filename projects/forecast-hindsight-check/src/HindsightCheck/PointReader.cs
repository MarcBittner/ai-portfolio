using Npgsql;

namespace HindsightCheck;

public sealed record PointValue(DateTime Init, int Revision, int Lead, double Value);
public sealed record PointHour(DateTime Valid, PointValue? Known, PointValue? Archive, double? Observed);
public sealed record PointSeries(double Lat, double Lon, int Cell, double CellLat, double CellLon, double DistanceKm, DateTime AsOf, int Changed,
    IReadOnlyList<PointHour> Hours, Cost Cost);

/// <summary>The next 36 hours at one place, as known at a moment, beside what the archive says today.</summary>
public sealed class PointReader(NpgsqlDataSource source, Lake lake)
{
    const int Hours = 36;
    const double MaxKm = 25;

    public async Task<PointSeries> Read(double lat, double lon, DateTime asOf, string clock, string variable)
    {
        if (!(lat is >= -90 and <= 90 && lon is >= -180 and <= 180)) throw new BadInput("Latitude is -90 to 90 and longitude -180 to 180.");
        await using var db = await source.OpenConnectionAsync();
        var now = await db.One<DateTime>("select now from platform");
        if (asOf > now) throw new BadInput($"That moment has not happened yet. The platform clock says {now:d MMM HH:mm}Z.");
        if (asOf < SampleData.FirstRun) throw new BadInput($"The store starts on {SampleData.FirstRun:d MMM yyyy}.");

        var (cell, km) = (await db.List("""
            select g.id, st_distance(g.geog, q.p) / 1000 from grid_cell g, (select st_makepoint($2, $1)::geography as p) q
            order by g.geog <-> q.p limit 1
            """, r => (r.GetInt32(0), r.GetDouble(1)), lat, lon)).Single();
        if (km > MaxKm) throw new BadInput($"The nearest grid cell is {km:0} km away. The grid covers 41.0 to 42.75 N and 95.25 to 98.0 W.");

        var first = new DateTime(asOf.Ticks - asOf.Ticks % TimeSpan.TicksPerHour, DateTimeKind.Utc).AddHours(1);
        var picks = await db.List("""
            select v.valid, k.init_time, k.revision, k.path, a.init_time, a.revision, a.path, o.value
            from generate_series($1::timestamptz, $2::timestamptz, interval '1 hour') v(valid)
            left join lateral known_part(v.valid, $3, $4) k on true
            left join lateral archive_part(v.valid, v.valid) a on true
            left join current_observation o on o.valid_time = v.valid and o.variable = $5 and not o.stuck
              and o.station = (select s.id from station s where st_dwithin(s.geog, st_makepoint($7, $6)::geography, 2000) limit 1)
            order by v.valid
            """, r => (Valid: r.GetDateTime(0), Known: At(r, 1), Archive: At(r, 4), Observed: r.IsDBNull(7) ? (double?)null : r.GetDouble(7)),
            first, first.AddHours(Hours - 1), asOf, clock, variable, lat, lon);

        var read = lake.Open(variable);
        async Task<PointValue?> Value((DateTime Init, int Revision, string Path)? p, DateTime valid)
        {
            if (p is not { } x) return null;
            var lead = (int)(valid - x.Init).TotalHours;
            return new(x.Init, x.Revision, lead, await read.Value(x.Path, cell, lead));
        }
        var hours = new List<PointHour>();
        foreach (var p in picks) hours.Add(new(p.Valid, await Value(p.Known, p.Valid), null, p.Observed));
        var cost = read.Cost;
        for (var i = 0; i < picks.Count; i++) hours[i] = hours[i] with { Archive = await Value(picks[i].Archive, picks[i].Valid) };

        var (files, bytes) = await Checker.LakeSize(db);
        var centre = Grid.Centre(cell);
        return new(lat, lon, cell, centre.Lat, centre.Lon, Math.Round(km, 1), asOf,
            hours.Count(h => h.Known is not null && h.Archive is not null && (h.Known.Init, h.Known.Revision) != (h.Archive.Init, h.Archive.Revision)),
            hours, new(cost.Files, cost.RowGroups, cost.Bytes, files, bytes));
    }

    static (DateTime, int, string)? At(NpgsqlDataReader r, int i) => r.IsDBNull(i) ? null : (r.GetDateTime(i), r.GetInt32(i + 1), r.GetString(i + 2));
}
