using System.Text.Json;
using LiteDB;

namespace PumpHistory;

public interface IRawStore
{
    void Put(Guid id, Upload upload);
    Upload? Get(Guid id);
    void Clear();
}

// Embedded document database holding each upload exactly as received. A hosted deployment would
// implement the same interface over Cosmos DB or MongoDB.
public sealed class LiteRawStore : IRawStore, IDisposable
{
    readonly LiteDatabase _db;
    public LiteRawStore(string path) => _db = new LiteDatabase(path);

    ILiteCollection<BsonDocument> Docs => _db.GetCollection("uploads");

    public void Put(Guid id, Upload upload) =>
        Docs.Upsert(new BsonDocument { ["_id"] = id, ["body"] = System.Text.Json.JsonSerializer.Serialize(upload, Json.Web) });

    public Upload? Get(Guid id) =>
        Docs.FindById(id) is { } d ? System.Text.Json.JsonSerializer.Deserialize<Upload>(d["body"].AsString, Json.Web) : null;

    public void Clear() => Docs.DeleteAll();
    public void Dispose() => _db.Dispose();
}

static class Json
{
    public static readonly System.Text.Json.JsonSerializerOptions Web = new(System.Text.Json.JsonSerializerDefaults.Web);
}
