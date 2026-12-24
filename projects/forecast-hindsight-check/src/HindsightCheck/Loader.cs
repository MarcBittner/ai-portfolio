using System.Text;
using System.Text.Json;
using Npgsql;

namespace HindsightCheck;

public sealed record LoadResult(string Outcome, string Message);
public sealed class LoaderCrash(string message) : Exception(message);
public sealed class BadInput(params string[] errors) : Exception(errors.FirstOrDefault())
{
    public IReadOnlyList<string> Errors { get; } = errors;
}

public static class Catalog
{
    public static string SourceHash(string key) => Lake.Hash(Encoding.UTF8.GetBytes(key));

    /// <summary>File first, catalog row second. Until the row commits no query can see the file.</summary>
    public static async Task<object> Store(NpgsqlConnection db, Lake lake, Block b, DateTime received, string sourceKey, string origin,
        bool crashBeforeCommit = false)
    {
        var hash = SourceHash(sourceKey);
        var revision = await db.One<int>("""
            select coalesce(max(revision), 0) + 1 from part
            where init_time = $1 and lead_min <= $3 and lead_max >= $2
            """, b.Init, b.LeadMin, b.LeadMax);
        var bytes = await Lake.Encode(b, revision, received);
        var name = Lake.NameFor(b, hash);
        await lake.Put(name, bytes);
        if (crashBeforeCommit)
            throw new LoaderCrash($"The loader stopped after writing {name}. The file is in the lake, but the catalog was not committed, so no query can see it. Press Load to try again.");
        await db.Run("""
            insert into part (init_time, lead_min, lead_max, revision, published_at, received_at, path, bytes, row_count, source_hash, origin)
            values ($1, $2, $3, $4, $5::timestamptz, $6, $7, $8, $9, $10, $11)
            """, b.Init, b.LeadMin, b.LeadMax, revision, b.PublishedAt, received, name, (long)bytes.Length, b.Count, hash, origin);
        return DeltaLog.Add(name, bytes.Length, received);
    }
}

public sealed class Loader(NpgsqlDataSource source, Lake lake)
{
    const string Lock = "select pg_advisory_xact_lock(hashtext(current_schema()))";

    /// <summary>What is wrong with a delivery, or null. Units come first: they are the usual reason for the rest.</summary>
    public static string? Problem(Block b, DateTime now)
    {
        if (b.PublishedAt is { } p && p < b.Init) return "The release time is before the run started.";
        if (b.PublishedAt > now) return "The release time is in the future.";
        var gaps = b.Wind.Zip(b.Temp).Count(v => float.IsNaN(v.First) || float.IsNaN(v.Second));
        if (gaps > 0) return $"{gaps} of {b.Count} grid values are missing.";
        if (LooksKelvin(b)) return $"Temperature runs from {b.Temp.Min():0.0} to {b.Temp.Max():0.0}. That is kelvin, and this store keeps °C.";
        if (b.Temp.Min() < -60 || b.Temp.Max() > 55) return $"Temperature of {b.Temp.Min():0.0} to {b.Temp.Max():0.0} °C is outside -60 to 55.";
        if (b.Wind.Min() < 0 || b.Wind.Max() > 75) return $"Wind of {b.Wind.Min():0.0} to {b.Wind.Max():0.0} m/s is outside 0 to 75.";
        return null;
    }

    static bool LooksKelvin(Block b) => b.Temp.Min() > 200 && b.Temp.Max() < 330;

    public async Task<LoadResult> Load(string id, bool crash = false, bool fromKelvin = false)
    {
        var info = SampleData.Deliveries.FirstOrDefault(d => d.Id == id) ?? throw new BadInput($"There is no delivery called '{id}'.");
        LoadResult result;
        await using (var db = await source.OpenConnectionAsync())
        await using (var tx = await db.BeginTransactionAsync())
        {
            await db.Run(Lock);
            var received = (await db.One<DateTime>("select now from platform")).AddMinutes(10);
            result = info.Forecast
                ? await LoadRun(db, info, received, crash, fromKelvin)
                : await LoadReadings(db, info, received, crash);
            if (result.Outcome != "duplicate")
                await db.Run("update delivery set state = $2, message = $3 where id = $1", id, result.Outcome, result.Message);
            if (result.Outcome == "loaded") await db.Run("update platform set now = $1", received);
            await tx.CommitAsync();
        }
        await DeltaLog.Copy(source, lake);
        return result;
    }

    async Task<LoadResult> LoadRun(NpgsqlConnection db, DeliveryInfo info, DateTime received, bool crash, bool fromKelvin)
    {
        var bytes = await File.ReadAllBytesAsync(Path.Combine(lake.Landing, info.Id + ".parquet"));
        var content = Lake.Hash(bytes);
        var already = await db.List("select revision from part where source_hash in ($1, $2)", r => r.GetInt32(0),
            Catalog.SourceHash(Key(content)), Catalog.SourceHash(Key(content + ":kelvin")));
        if (already.Count > 0)
            return new("duplicate", $"Skipped. The same content is already stored as version {already[0]}.");

        var block = await Lake.Decode(bytes);
        if (fromKelvin && LooksKelvin(block))
        {
            block = block with { Temp = block.Temp.Select(t => (float)Math.Round(t - 273.15, 2)).ToArray() };
            content += ":kelvin";
        }
        if (Problem(block, received) is { } problem) return new("held", problem + " Nothing was stored.");

        var add = await Catalog.Store(db, lake, block, received, Key(content), info.Id, crash);
        await DeltaLog.Append(db, "WRITE", received, [add]);
        var revision = await db.One<int>("select revision from part where origin = $1", info.Id);
        return new("loaded", $"Stored as version {revision}, known here since {received:d MMM HH:mm}Z. {block.Count:N0} rows, nothing overwritten.");
    }

    static string Key(string content) => "delivery:" + content;

    async Task<LoadResult> LoadReadings(NpgsqlConnection db, DeliveryInfo info, DateTime received, bool crash)
    {
        if (await db.One<bool>("select exists (select 1 from observation where origin = $1)", info.Id))
            return new("duplicate", "Skipped. These readings are already stored as version 2.");
        var file = JsonSerializer.Deserialize<ReadingFile>(await File.ReadAllTextAsync(Path.Combine(lake.Landing, info.Id + ".json")))!;
        await db.Run("""
            insert into observation
            select $1, $2, r.valid, (select coalesce(max(o.revision), 0) + 1 from observation o
                                     where o.station = $1 and o.variable = $2 and o.valid_time = r.valid), r.value, $5, $6
            from unnest($3, $4) r(valid, value)
            """, file.Station, file.Variable, file.Readings.Select(r => r.Valid).ToArray(), file.Readings.Select(r => r.Value).ToArray(),
            received, info.Id);
        if (crash) throw new LoaderCrash("The loader stopped before its commit. The readings were rolled back. Press Load to try again.");
        return new("loaded", $"{file.Readings.Length} readings stored as version 2, known here since {received:d MMM HH:mm}Z. The first ones are kept.");
    }

    public async Task Reset()
    {
        await using (var db = await source.OpenConnectionAsync())
        await using (var tx = await db.BeginTransactionAsync())
        {
            await db.Run(Lock);
            var gone = await db.List("delete from part where origin <> 'feed' returning path", r => r.GetString(0));
            await db.Run("delete from observation where origin <> 'feed'");
            await db.Run("update delivery set state = 'waiting', message = ''");
            await db.Run("update platform set now = $1", SampleData.Now);
            if (gone.Count > 0) await DeltaLog.Append(db, "DELETE", SampleData.Now, gone.Select(p => DeltaLog.Remove(p, SampleData.Now)));
            await tx.CommitAsync();
        }
        await DeltaLog.Copy(source, lake);
    }
}
