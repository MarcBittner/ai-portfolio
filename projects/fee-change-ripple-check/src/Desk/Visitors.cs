using System.Collections.Concurrent;
using FeeChange.AccountService;
using FeeChange.Contracts;

namespace FeeChange.Desk;

/// <summary>Each visitor who releases something gets a copy of the system of their own.</summary>
public sealed class Visitors(Database database)
{
    private const int Most = 40;
    private readonly ConcurrentDictionary<string, DateTime> seen = new();

    public static bool Valid(string? id) => id is { Length: 32 } && id.All(char.IsAsciiHexDigitLower);

    private readonly ConcurrentDictionary<string, bool> proven = new();

    public bool Proven(string? id) => id is not null && proven.ContainsKey(id);

    public void MarkProven(string id) => proven[id] = true;

    public async Task<Proof> Proof(string? id) => await Use(id, Audit.Check);

    /// <summary>Runs against the visitor's copy, or against a fresh one, and undoes whatever the work did.</summary>
    public async Task<T> Use<T>(string? id, Func<Npgsql.NpgsqlConnection, Task<T>> work)
    {
        if (id is null || !seen.ContainsKey(id))
        {
            await using var fresh = await database.Scratch();
            return await work(fresh.Db);
        }
        seen[id] = DateTime.UtcNow;
        await using var db = await database.Connect();
        await using var tx = await db.BeginTransactionAsync();
        await db.Run($"SET LOCAL search_path TO v_{id}");
        var result = await work(db);
        await tx.RollbackAsync();
        return result;
    }

    public async Task ReleaseTwoPeopleRule(string id)
    {
        await using var db = await database.Connect();
        await using var tx = await db.BeginTransactionAsync();
        if (!seen.ContainsKey(id))
        {
            await db.Run($"DROP SCHEMA IF EXISTS v_{id} CASCADE; CREATE SCHEMA v_{id}; SET LOCAL search_path TO v_{id}");
            await Accounts.Create(db);
        }
        await db.Run($"SET LOCAL search_path TO v_{id}");
        if (!await Audit.Installed(db)) await db.Run(Accounts.TwoPeopleRule);
        await tx.CommitAsync();
        seen[id] = DateTime.UtcNow;
        foreach (var old in seen.OrderByDescending(s => s.Value).Skip(Most).ToList()) await Reset(old.Key);
    }

    public async Task Reset(string id)
    {
        seen.TryRemove(id, out _);
        proven.TryRemove(id, out _);
        await using var db = await database.Connect();
        await db.Run($"DROP SCHEMA IF EXISTS v_{id} CASCADE");
    }
}
