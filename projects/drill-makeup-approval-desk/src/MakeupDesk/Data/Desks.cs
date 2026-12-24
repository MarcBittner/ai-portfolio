using System.Collections.Concurrent;
using Microsoft.Data.Sqlite;

namespace MakeupDesk.Data;

/// <summary>
/// Picks the store for a request. With MAKEUP_SQL or MAKEUP_FILE every visitor and every web server shares one desk.
/// Without them, as in the public demo, each browser gets its own SQLite file, named by a random cookie.
/// </summary>
public sealed class Desks
{
    const string Cookie = "desk";
    static readonly string NoVisitor = Guid.Empty.ToString("N");     // the desk that /health reads

    readonly Store? _shared;
    readonly string _folder;
    readonly int _keep;
    readonly ConcurrentDictionary<string, Lazy<Store>> _open = new();
    readonly object _tidy = new();

    public Desks(IConfiguration settings)
    {
        _folder = settings["MAKEUP_FOLDER"] ?? Path.Combine(Path.GetTempPath(), "makeup-desks");
        _keep = settings.GetValue("MAKEUP_VISITORS", 200);
        if (settings["MAKEUP_SQL"] is { Length: > 0 } sql) _shared = new SqlServerStore(sql);
        else if (settings["MAKEUP_FILE"] is { Length: > 0 } file) _shared = new SqliteStore(file);
        if (_shared is not null) _shared.Prepare();
        else Directory.CreateDirectory(_folder);
    }

    public Store For(HttpContext http)
    {
        if (_shared is not null) return _shared;
        if (!http.Request.Path.StartsWithSegments("/api")) return Open(NoVisitor);
        if (!Guid.TryParseExact(http.Request.Cookies[Cookie], "N", out var id))
        {
            id = Guid.NewGuid();
            http.Response.Cookies.Append(Cookie, id.ToString("N"),
                new CookieOptions { HttpOnly = true, SameSite = SameSiteMode.Lax, MaxAge = TimeSpan.FromDays(7) });
        }
        return Open(id.ToString("N"));
    }

    Store Open(string id)
    {
        var file = Path.Combine(_folder, $"{id}.db");
        if (!File.Exists(file)) { _open.TryRemove(id, out _); RemoveOldest(); }
        var store = _open.GetOrAdd(id, _ => new(() => { var s = new SqliteStore(file); s.Prepare(); return s; })).Value;
        File.SetLastWriteTimeUtc(file, DateTime.UtcNow);
        return store;
    }

    void RemoveOldest()
    {
        lock (_tidy)
        {
            var old = new DirectoryInfo(_folder).GetFiles("*.db").OrderByDescending(f => f.LastWriteTimeUtc).Skip(Math.Max(0, _keep - 1));
            foreach (var file in old)
            {
                _open.TryRemove(Path.GetFileNameWithoutExtension(file.Name), out _);
                using (var db = new SqliteConnection(SqliteStore.Address(file.FullName))) SqliteConnection.ClearPool(db);
                foreach (var end in new[] { "", "-wal", "-shm" }) File.Delete(file.FullName + end);
            }
        }
    }
}
