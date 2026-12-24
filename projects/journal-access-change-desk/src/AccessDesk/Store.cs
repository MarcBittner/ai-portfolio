using System.Text.Json;
using Azure;
using Azure.Identity;
using Azure.Storage.Blobs;
using Azure.Storage.Blobs.Models;

namespace AccessDesk;

/// <summary>One visitor's desk: the contracts, the log, the published site and how it got there. Stamp changes with every save.</summary>
public record Desk(string Stamp, Contracts Contracts, List<Read> Log, Site Site, List<Version> Versions)
{
    const int KeptVersions = 12;

    public static Desk From(Tables tables)
    {
        var (contracts, site, log) = TableFile.Read(tables);
        var totals = new Replay(contracts, log).Count(site);
        return new(NewStamp(), contracts, log, site, [new(1, DateTime.UtcNow, "As loaded", null, site, totals.LockedOut, totals.Leaked)]);
    }

    public Desk Publish(Preview p, string? reason) => this with
    {
        Stamp = NewStamp(), Site = p.Site,
        // The first version is what the log was recorded against, so it is never dropped.
        Versions = [Versions[0], .. Versions.Skip(1).TakeLast(KeptVersions - 2), new(Versions[^1].Number + 1, DateTime.UtcNow, p.What, reason, p.Site, p.After.LockedOut, p.After.Leaked)],
    };

    /// <summary>A copy that comes back from a browser is a stranger's input, so it passes the same checks as pasted tables.</summary>
    public Desk Checked()
    {
        try
        {
            if (Stamp is not { Length: > 0 and <= 40 } || Versions.Count is 0 or > KeptVersions) throw new Refused();
            var (contracts, _, log) = TableFile.Read(TableFile.Write(Contracts, Site, Log));
            var oneRead = log.Take(1).ToList();
            Site Clean(Site s)
            {
                if (s.Holds.Count > 100 || s.Holds.Any(h => contracts.Titles.All(t => t.Id != h.Title))) throw new Refused();
                return TableFile.Read(TableFile.Write(contracts, s, oneRead)).Site with { Holds = s.Holds };
            }
            if (Versions.Zip(Versions.Skip(1)).Any(v => v.First.Number >= v.Second.Number) || Versions.Any(v => v.What.Length > 4000 || v.Reason?.Length > 400)) throw new Refused();
            return this with { Contracts = contracts, Log = log, Site = Clean(Site), Versions = [.. Versions.Select(v => v with { Site = Clean(v.Site) })] };
        }
        catch (Exception e) when (e is Refused or NullReferenceException or ArgumentException)
        {
            throw new Refused("The copy in this browser cannot be read. Press Reset sample data to start again.");
        }
    }

    static string NewStamp() => Guid.NewGuid().ToString("N");
}

public interface IStore
{
    string Name { get; }
    Task<(Desk Desk, string Tag)?> Load(string id);
    /// <summary>Saves only if the stored desk still carries this tag, or does not exist when the tag is null. False means somebody else was first.</summary>
    Task<bool> Save(string id, Desk desk, string? tag);
}

/// <summary>Forgets a desk after two idle hours, or sooner when space runs out. The visitor's browser keeps a copy.</summary>
public sealed class MemoryStore(TimeProvider clock, int maxBytes = 48_000_000) : IStore
{
    readonly Dictionary<string, (byte[] Json, string Tag, DateTimeOffset Used)> _desks = [];
    readonly object _gate = new();

    public string Name => "memory";

    public Task<(Desk Desk, string Tag)?> Load(string id)
    {
        byte[] json;
        string tag;
        lock (_gate)
        {
            Forget();
            if (!_desks.TryGetValue(id, out var found)) return Task.FromResult<(Desk, string)?>(null);
            _desks[id] = found with { Used = clock.GetUtcNow() };
            (json, tag) = (found.Json, found.Tag);
        }
        return Task.FromResult<(Desk, string)?>((Json.Read(json), tag));
    }

    public Task<bool> Save(string id, Desk desk, string? tag)
    {
        var json = Json.Write(desk);
        lock (_gate)
        {
            Forget();
            var exists = _desks.TryGetValue(id, out var found);
            if (exists ? found.Tag != tag : tag != null) return Task.FromResult(false);
            _desks[id] = (json, desk.Stamp, clock.GetUtcNow());
            while (_desks.Count > 1 && _desks.Values.Sum(d => (long)d.Json.Length) > maxBytes) _desks.Remove(_desks.Where(d => d.Key != id).MinBy(d => d.Value.Used).Key);
            return Task.FromResult(true);
        }
    }

    void Forget()
    {
        var limit = clock.GetUtcNow().AddHours(-2);
        foreach (var id in _desks.Where(d => d.Value.Used < limit).Select(d => d.Key).ToList()) _desks.Remove(id);
    }
}

/// <summary>One blob for each desk. The ETag condition makes the storage account decide which of two publishers was first.</summary>
public sealed class BlobStore(BlobContainerClient container) : IStore
{
    public string Name => "Azure Blob Storage";

    BlobClient Blob(string id) => container.GetBlobClient($"desks/{id}.json");

    public async Task<(Desk Desk, string Tag)?> Load(string id)
    {
        try
        {
            var blob = await Blob(id).DownloadContentAsync();
            return (Json.Read(blob.Value.Content.ToArray()), blob.Value.Details.ETag.ToString());
        }
        catch (RequestFailedException e) when (e.Status == 404) { return null; }
    }

    public async Task<bool> Save(string id, Desk desk, string? tag)
    {
        var condition = tag == null ? new BlobRequestConditions { IfNoneMatch = ETag.All } : new BlobRequestConditions { IfMatch = new ETag(tag) };
        try
        {
            await Blob(id).UploadAsync(new BinaryData(Json.Write(desk)), new BlobUploadOptions { Conditions = condition, HttpHeaders = new() { ContentType = "application/json" } });
            return true;
        }
        // If the answer to our own write was lost, the client library sends it again and meets the ETag that write left behind.
        // The stamp tells our own save from somebody else's.
        catch (RequestFailedException e) when (e.Status is 409 or 412) { return (await Load(id))?.Desk.Stamp == desk.Stamp; }
    }
}

public static class Json
{
    static readonly JsonSerializerOptions Options = new(JsonSerializerDefaults.Web);
    public static byte[] Write(Desk desk) => JsonSerializer.SerializeToUtf8Bytes(desk, Options);
    public static Desk Read(byte[] json) => JsonSerializer.Deserialize<Desk>(json, Options)!;
}

public static class Stores
{
    /// <summary>Azure when an account is configured, by managed identity or connection string. Memory otherwise.</summary>
    public static IStore From(IConfiguration settings)
    {
        var options = new BlobClientOptions { Retry = { MaxRetries = 2, NetworkTimeout = TimeSpan.FromSeconds(8) } };
        var container = settings["BLOB_CONTAINER"] is { Length: > 0 } name ? name : "access-desk";
        if (settings["BLOB_ACCOUNT_URL"] is { Length: > 0 } url)
        {
            var identity = new ManagedIdentityCredential(settings["AZURE_CLIENT_ID"] is { Length: > 0 } client ? ManagedIdentityId.FromUserAssignedClientId(client) : ManagedIdentityId.SystemAssigned);
            return new BlobStore(new BlobServiceClient(new Uri(url), identity, options).GetBlobContainerClient(container));
        }
        if (settings["BLOB_CONNECTION_STRING"] is { Length: > 0 } text) return new BlobStore(new BlobContainerClient(text, container, options));
        return new MemoryStore(TimeProvider.System);
    }
}
