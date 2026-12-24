using System.Security.Cryptography;
using Parquet;
using Parquet.Data;
using Parquet.Schema;

namespace HindsightCheck;

/// <summary>The invented region: 8 rows by 12 columns of cells a quarter degree apart, stored in 4 by 4 tiles.</summary>
public static class Grid
{
    public const int Rows = 8, Cols = 12, Cells = Rows * Cols, Tiles = 6, TileCells = 16;
    public const double South = 41.0, West = -98.0, Step = 0.25;

    public static int Tile(int cell) => cell / Cols / 4 * 3 + cell % Cols / 4;
    public static (double Lat, double Lon) Centre(int cell) => (South + cell / Cols * Step, West + cell % Cols * Step);
    public static IEnumerable<int> InTile(int tile) => Enumerable.Range(0, Cells).Where(c => Tile(c) == tile);
}

/// <summary>Part of one model run: every cell for a range of forecast hours.</summary>
public sealed record Block(DateTime Init, int LeadMin, int LeadMax, DateTime? PublishedAt, float[] Wind, float[] Temp)
{
    public int Index(int lead, int cell) => (lead - LeadMin) * Grid.Cells + cell;
    public int Count => (LeadMax - LeadMin + 1) * Grid.Cells;
}

public sealed record ReadCost(int Files, int RowGroups, long Bytes);

/// <summary>Counts what a read really pulls from storage.</summary>
sealed class CountingStream(Stream inner) : Stream
{
    public long BytesRead { get; private set; }
    public override int Read(byte[] buffer, int offset, int count) => Count(inner.Read(buffer, offset, count));
    public override int Read(Span<byte> buffer) => Count(inner.Read(buffer));
    public override async ValueTask<int> ReadAsync(Memory<byte> buffer, CancellationToken ct = default) =>
        Count(await inner.ReadAsync(buffer, ct));
    public override async Task<int> ReadAsync(byte[] buffer, int offset, int count, CancellationToken ct) =>
        Count(await inner.ReadAsync(buffer.AsMemory(offset, count), ct));
    int Count(int n) { BytesRead += n; return n; }
    public override long Seek(long offset, SeekOrigin origin) => inner.Seek(offset, origin);
    public override long Position { get => inner.Position; set => inner.Position = value; }
    public override long Length => inner.Length;
    public override bool CanRead => true;
    public override bool CanSeek => true;
    public override bool CanWrite => false;
    public override void Flush() { }
    public override void SetLength(long value) => throw new NotSupportedException();
    public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    protected override void Dispose(bool disposing) { if (disposing) inner.Dispose(); base.Dispose(disposing); }
}

/// <summary>Parquet files, one row group per tile, so one place is read without the rest of the grid.</summary>
public sealed class Lake(string root)
{
    static readonly DataField<int> Lead = new("lead_hours"), Cell = new("cell_id"), Revision = new("revision");
    static readonly DataField<float> Wind = new("wind_speed_80m"), Temp = new("temperature_2m");
    static readonly DataField Init = Stamp("init_time", false), Published = Stamp("published_at", true),
        Received = Stamp("received_at", false);
    static readonly ParquetSchema Schema = new(Init, Lead, Cell, Revision, Published, Received, Wind, Temp);

    static DataField Stamp(string name, bool nullable) =>
        new DateTimeDataField(name, DateTimeFormat.Timestamp, true, DateTimeTimeUnit.Micros, nullable);

    public string Table => Path.Combine(root, "forecasts");
    public string Landing => Path.Combine(root, "landing");

    public void Clear()
    {
        foreach (var dir in new[] { Table, Landing })
            if (Directory.Exists(dir)) Directory.Delete(dir, true);
        Directory.CreateDirectory(Path.Combine(Table, "_delta_log"));
        Directory.CreateDirectory(Landing);
    }

    public static async Task<byte[]> Encode(Block b, int revision, DateTime received)
    {
        using var ms = new MemoryStream();
        using (var writer = await ParquetWriter.CreateAsync(Schema, ms))
        {
            writer.CompressionMethod = CompressionMethod.Snappy;
            for (var tile = 0; tile < Grid.Tiles; tile++)
            {
                var keys = (from c in Grid.InTile(tile)
                            from l in Enumerable.Range(b.LeadMin, b.LeadMax - b.LeadMin + 1)
                            select (Cell: c, Lead: l)).ToArray();
                using var rg = writer.CreateRowGroup();
                await rg.WriteColumnAsync(new DataColumn(Init, Fill(keys.Length, b.Init)));
                await rg.WriteColumnAsync(new DataColumn(Lead, keys.Select(k => k.Lead).ToArray()));
                await rg.WriteColumnAsync(new DataColumn(Cell, keys.Select(k => k.Cell).ToArray()));
                await rg.WriteColumnAsync(new DataColumn(Revision, Fill(keys.Length, revision)));
                await rg.WriteColumnAsync(new DataColumn(Published, Fill(keys.Length, b.PublishedAt)));
                await rg.WriteColumnAsync(new DataColumn(Received, Fill(keys.Length, received)));
                await rg.WriteColumnAsync(new DataColumn(Wind, keys.Select(k => b.Wind[b.Index(k.Lead, k.Cell)]).ToArray()));
                await rg.WriteColumnAsync(new DataColumn(Temp, keys.Select(k => b.Temp[b.Index(k.Lead, k.Cell)]).ToArray()));
            }
        }
        return ms.ToArray();
    }

    static T[] Fill<T>(int n, T value) { var a = new T[n]; Array.Fill(a, value); return a; }

    /// <summary>Same delivery, same name: a retry after a crash replaces its own half-finished work.</summary>
    public static string NameFor(Block b, string sourceHash) =>
        $"run-{b.Init:yyyyMMdd'T'HH'Z'}-f{b.LeadMin:000}-f{b.LeadMax:000}-{sourceHash[..12]}.parquet";

    public async Task Put(string name, byte[] bytes)
    {
        var target = Path.Combine(Table, name);
        var temp = target + "." + Guid.NewGuid().ToString("N") + ".tmp";
        await File.WriteAllBytesAsync(temp, bytes);
        File.Move(temp, target, true);
    }

    public bool Exists(string name) => File.Exists(Path.Combine(Table, name));

    /// <summary>Reads a delivery file as the source sent it: complete, or not at all.</summary>
    public static async Task<Block> Decode(byte[] bytes)
    {
        using var reader = await ParquetReader.CreateAsync(new MemoryStream(bytes));
        var rows = new List<(int Lead, int Cell, float Wind, float Temp)>();
        DateTime init = default;
        DateTime? published = null;
        for (var g = 0; g < reader.RowGroupCount; g++)
        {
            using var rg = reader.OpenRowGroupReader(g);
            async Task<T[]> Col<T>(DataField f) => (T[])(await rg.ReadColumnAsync(f)).Data;
            var lead = await Col<int>(Lead);
            var cell = await Col<int>(Cell);
            var wind = await Col<float>(Wind);
            var temp = await Col<float>(Temp);
            init = Utc((await Col<DateTime>(Init))[0]);
            published = (await Col<DateTime?>(Published))[0] is { } p ? Utc(p) : null;
            for (var i = 0; i < lead.Length; i++) rows.Add((lead[i], cell[i], wind[i], temp[i]));
        }
        int min = rows.Min(r => r.Lead), max = rows.Max(r => r.Lead);
        var block = new Block(init, min, max, published, new float[(max - min + 1) * Grid.Cells], new float[(max - min + 1) * Grid.Cells]);
        Array.Fill(block.Wind, float.NaN);
        Array.Fill(block.Temp, float.NaN);
        foreach (var r in rows)
        {
            block.Wind[block.Index(r.Lead, r.Cell)] = r.Wind;
            block.Temp[block.Index(r.Lead, r.Cell)] = r.Temp;
        }
        return block;
    }

    static DateTime Utc(DateTime t) => DateTime.SpecifyKind(t, DateTimeKind.Utc);

    public static string Hash(byte[] bytes) => Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();

    /// <summary>A reader for one request. Each tile of each file is fetched once, however many rows ask for it.</summary>
    public sealed class Session(Lake lake, string variable)
    {
        readonly Dictionary<(string, int), Dictionary<(int Lead, int Cell), float>> _tiles = [];
        readonly HashSet<string> _files = [];
        long _bytes;

        public ReadCost Cost => new(_files.Count, _tiles.Count, _bytes);

        public async Task<double> Value(string path, int cell, int lead)
        {
            var key = (path, Grid.Tile(cell));
            if (!_tiles.TryGetValue(key, out var tile))
            {
                await using var stream = new CountingStream(new FileStream(Path.Combine(lake.Table, path),
                    FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete, 1));
                using var reader = await ParquetReader.CreateAsync(stream);
                using var rg = reader.OpenRowGroupReader(key.Item2);
                var leads = (int[])(await rg.ReadColumnAsync(Lead)).Data;
                var cells = (int[])(await rg.ReadColumnAsync(Cell)).Data;
                var values = (float[])(await rg.ReadColumnAsync(variable == Variables.Wind ? Wind : Temp)).Data;
                tile = [];
                for (var i = 0; i < leads.Length; i++) tile[(leads[i], cells[i])] = values[i];
                _tiles[key] = tile;
                _files.Add(path);
                _bytes += stream.BytesRead;
            }
            return Math.Round(tile[(lead, cell)], 2);
        }
    }

    public Session Open(string variable) => new(this, variable);
}

public static class Variables
{
    public const string Wind = "wind_speed_80m", Temp = "temperature_2m";
    public static bool Known(string v) => v is Wind or Temp;
}
