using LiteDB;

namespace Packager;

public record Neighbour(string App, string Engine, string InstallArgs, string DetectionKind, double Score);

/// <summary>Catalogue and agent memory as documents in LiteDB, held in memory so a restart is a clean slate.</summary>
public sealed class Store : IDisposable
{
    private readonly LiteDatabase _db = new(new MemoryStream());
    private readonly List<(CatalogEntry Entry, float[] Vector)> _index;

    public Store()
    {
        var catalog = _db.GetCollection<CatalogEntry>("catalog");
        catalog.InsertBulk(Data.Catalog.Select(c => new CatalogEntry
        {
            App = c.App, Vendor = c.Vendor, Category = c.Category, Engine = c.Engine,
            InstallArgs = c.InstallArgs, DetectionKind = c.DetectionKind, Notes = c.Notes,
        }));
        _index = catalog.FindAll().Select(c => (c, Vectors.Embed(c.Text))).ToList();
    }

    public IReadOnlyList<CatalogEntry> Catalog => _index.Select(x => x.Entry).ToList();

    public List<Neighbour> Similar(string query, string engine, int take = 3)
    {
        var q = Vectors.Embed(query);
        return _index.Where(x => engine == "unknown" || x.Entry.Engine == engine)
            .Select(x => new Neighbour(x.Entry.App, x.Entry.Engine, x.Entry.InstallArgs, x.Entry.DetectionKind, Math.Round(Vectors.Cosine(q, x.Vector), 3)))
            .OrderByDescending(n => n.Score).Take(take).ToList();
    }

    public Lesson? Recall(string vendor, string engine)
    {
        var key = $"{vendor}|{engine}";
        return _db.GetCollection<Lesson>("lessons").FindOne(l => l.Key == key);
    }

    public List<Lesson> Lessons => _db.GetCollection<Lesson>("lessons").FindAll().ToList();

    public void Remember(string vendor, string engine, string detectionKind)
    {
        var col = _db.GetCollection<Lesson>("lessons");
        var key = $"{vendor}|{engine}";
        col.DeleteMany(l => l.Key == key);
        col.Insert(new Lesson { Key = key, DetectionKind = detectionKind, Text = $"{vendor} {engine} updates: detect by {detectionKind} rule; the first rule tried did not see the new version." });
    }

    public void Dispose() => _db.Dispose();
}
