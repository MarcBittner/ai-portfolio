using System.Security.Cryptography;
using Microsoft.Data.Sqlite;

namespace LineStop;

/// <summary>One visitor's own line: a small database in memory that nobody else reads.</summary>
public sealed class Session : IDisposable
{
    SqliteConnection _connection = null!;

    public Session()
    {
        Id = Convert.ToHexString(RandomNumberGenerator.GetBytes(16));
        Reset();
    }

    public string Id { get; }
    public Store Store { get; private set; } = null!;
    public string? Choice { get; set; }
    public long Touched { get; set; }
    public bool Dropped { get; private set; }

    /// <summary>Back to the first visit: a new database, unit 0412 waiting at station 3.</summary>
    public void Reset()
    {
        _connection?.Dispose();
        _connection = new SqliteConnection("Data Source=:memory:");
        _connection.Open();
        Store = new Store(_connection);
        Store.Create();
        Store.StepDone("start-1", Line0412.Unit, 1, Store.Helper(1));
        Store.StepDone("start-2", Line0412.Unit, 2, Store.Helper(2));
        Choice = null;
    }

    public void Dispose()
    {
        Dropped = true;
        _connection.Dispose();
    }
}

/// <summary>At most 200 visitors are kept; the one untouched longest is dropped.</summary>
public sealed class Sessions(TimeProvider time)
{
    public const int Limit = 200;
    readonly Dictionary<string, Session> _sessions = [];

    public int Count
    {
        get { lock (_sessions) return _sessions.Count; }
    }

    public Session Get(string? id)
    {
        lock (_sessions)
        {
            if (id is not null && _sessions.TryGetValue(id, out var known))
            {
                known.Touched = time.GetTimestamp();
                return known;
            }
            while (_sessions.Count >= Limit)
            {
                var oldest = _sessions.Values.MinBy(s => s.Touched)!;
                _sessions.Remove(oldest.Id);
                // Wait for a request that still uses it.
                lock (oldest) oldest.Dispose();
            }
            var session = new Session { Touched = time.GetTimestamp() };
            _sessions[session.Id] = session;
            return session;
        }
    }
}
