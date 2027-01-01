using System.Data.Common;
using System.Globalization;
using Platform.Api.Contracts;

namespace Platform.Api.Data;

public enum RecordKind { Stored, Repeat, Conflict, StepTaken, NoSession }

public sealed record Recorded(RecordKind Kind, Receipt? Receipt = null, string? Detail = null);

public sealed record StoredResult(
    int Headset, string ResultId, int StepId, string Outcome, int Score, int Seconds,
    string RecordedAt, int? HintsUsed, int? PausedSeconds, string ReceivedAt, bool Late);

public sealed record Delivery(int Headset, string ResultId, int Status, string Note);

public sealed class ResultStore(Database db)
{
    public Database Database => db;

    public Task CreateSessionAsync(string sessionId) =>
        db.ExecuteAsync("INSERT INTO sessions (id, closed_at) VALUES (@s, NULL)", ("@s", sessionId));

    public Task CloseSessionAsync(string sessionId) =>
        db.ExecuteAsync("UPDATE sessions SET closed_at = @at WHERE id = @s AND closed_at IS NULL", ("@at", Stamp(DateTimeOffset.UtcNow)), ("@s", sessionId));

    public async Task DeleteSessionAsync(string sessionId)
    {
        foreach (var table in new[] { "results", "deliveries" })
            await db.ExecuteAsync($"DELETE FROM {table} WHERE session_id = @s", ("@s", sessionId));
        await db.ExecuteAsync("DELETE FROM sessions WHERE id = @s", ("@s", sessionId));
    }

    /// <summary>
    /// One insert decides. The unique constraints, not a look beforehand, settle two copies that arrive together.
    /// </summary>
    public async Task<Recorded> RecordAsync(string sessionId, int headset, ResultValues v)
    {
        var recordedAt = Stamp(v.RecordedAt);
        var receivedAt = Stamp(DateTimeOffset.UtcNow);
        try
        {
            var rows = await db.ExecuteAsync(
                """
                INSERT INTO results (session_id, result_id, headset, step_id, outcome, score, seconds, recorded_at, hints_used, paused_seconds, received_at, late)
                SELECT @s, @r, @h, @step, @outcome, @score, @seconds, @recorded, @hints, @paused, @received,
                       CASE WHEN closed_at IS NULL THEN 0 ELSE 1 END
                FROM sessions WHERE id = @s
                """,
                ("@s", sessionId), ("@r", v.ResultId), ("@h", headset), ("@step", v.StepId), ("@outcome", v.Outcome),
                ("@score", v.Score), ("@seconds", v.Seconds), ("@recorded", recordedAt), ("@hints", v.HintsUsed),
                ("@paused", v.PausedSeconds), ("@received", receivedAt));
            if (rows == 0) return new(RecordKind.NoSession);
            var stored = await FindAsync(sessionId, v.ResultId);
            return new(RecordKind.Stored, ReceiptFor(stored!));
        }
        catch (DbException e) when (Database.IsDuplicateKey(e))
        {
            var first = await FindAsync(sessionId, v.ResultId);
            if (first is null) return new(RecordKind.StepTaken, Detail: $"Step {v.StepId} from this headset is already counted under another result.");
            var different = new List<string>();
            void Compare(string name, object? kept, object? sent)
            {
                if (!Equals(kept, sent)) different.Add($"{name}: stored {kept ?? "nothing"}, sent {sent ?? "nothing"}");
            }
            Compare("headset", first.Headset, headset);
            Compare("step", first.StepId, v.StepId);
            Compare("outcome", first.Outcome, v.Outcome);
            Compare("score", first.Score, v.Score);
            Compare("seconds", first.Seconds, v.Seconds);
            Compare("time recorded", first.RecordedAt, recordedAt);
            Compare("hints used", first.HintsUsed, v.HintsUsed);
            Compare("paused seconds", first.PausedSeconds, v.PausedSeconds);
            return different.Count == 0
                ? new(RecordKind.Repeat, ReceiptFor(first))
                : new(RecordKind.Conflict, Detail: "This result is already stored with other content. " + string.Join("; ", different) + ".");
        }
    }

    private async Task<StoredResult?> FindAsync(string sessionId, string resultId) =>
        (await db.QueryAsync(Select + " WHERE session_id = @s AND result_id = @r", Map, ("@s", sessionId), ("@r", resultId))).SingleOrDefault();

    public Task<List<StoredResult>> ResultsAsync(string sessionId) =>
        db.QueryAsync(Select + " WHERE session_id = @s ORDER BY headset, step_id", Map, ("@s", sessionId));

    public Task LogAsync(string sessionId, Delivery d) =>
        db.ExecuteAsync("INSERT INTO deliveries (id, session_id, headset, result_id, status, note) VALUES (@id, @s, @h, @r, @status, @note)",
            ("@id", Guid.NewGuid().ToString("N")), ("@s", sessionId), ("@h", d.Headset), ("@r", d.ResultId), ("@status", d.Status),
            ("@note", d.Note.Length > 400 ? d.Note[..400] : d.Note));

    public Task<List<Delivery>> DeliveriesAsync(string sessionId) =>
        db.QueryAsync("SELECT headset, result_id, status, note FROM deliveries WHERE session_id = @s",
            r => new Delivery(r.GetInt32(0), r.GetString(1), r.GetInt32(2), r.GetString(3)), ("@s", sessionId));

    private const string Select =
        "SELECT headset, result_id, step_id, outcome, score, seconds, recorded_at, hints_used, paused_seconds, received_at, late FROM results";

    private static StoredResult Map(DbDataReader r) => new(
        r.GetInt32(0), r.GetString(1), r.GetInt32(2), r.GetString(3), r.GetInt32(4), r.GetInt32(5), r.GetString(6),
        r.IsDBNull(7) ? null : r.GetInt32(7), r.IsDBNull(8) ? null : r.GetInt32(8), r.GetString(9), r.GetInt32(10) == 1);

    private static Receipt ReceiptFor(StoredResult s) => new(
        s.ResultId, s.Late ? "recorded_late" : "recorded", DateTimeOffset.Parse(s.ReceivedAt, CultureInfo.InvariantCulture));

    private static string Stamp(DateTimeOffset at) => at.UtcDateTime.ToString("yyyy-MM-ddTHH:mm:ss.fffZ", CultureInfo.InvariantCulture);
}
