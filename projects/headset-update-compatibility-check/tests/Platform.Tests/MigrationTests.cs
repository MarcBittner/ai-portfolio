using Platform.Api.Contracts;
using Platform.Api.Data;

namespace Platform.Tests;

public class MigrationTests
{
    // The insert as the release before the new column wrote it.
    private const string OldInsert =
        "INSERT INTO results (session_id, result_id, headset, step_id, outcome, score, seconds, recorded_at, hints_used, received_at, late) " +
        "VALUES ('s', @r, 5, @step, 'correct', 2, 30, '2027-01-01T10:00:00.000Z', NULL, '2027-01-01T10:00:01.000Z', 0)";

    [Fact]
    public async Task TheNewColumnBreaksNeitherTheOldRowsNorTheOldRelease()
    {
        await using var test = await TestDatabase.CreateAsync();
        var db = new Database(test.Provider, test.ConnectionString);
        var store = new ResultStore(db);
        await Migrations.ApplyAsync(db, upTo: 1);
        await store.CreateSessionAsync("s");
        await db.ExecuteAsync(OldInsert, ("@r", "before"), ("@step", 1));

        await Migrations.ApplyAsync(db);
        await Migrations.ApplyAsync(db);
        await db.ExecuteAsync(OldInsert, ("@r", "old-release"), ("@step", 2));
        var added = await store.RecordAsync("s", 5, new ResultValues("new-release", 3, "correct", 2, 30, DateTimeOffset.UtcNow, 0, 12));

        Assert.Equal(RecordKind.Stored, added.Kind);
        Assert.Equal(new int?[] { null, null, 12 }, (await store.ResultsAsync("s")).Select(r => r.PausedSeconds));
    }
}
