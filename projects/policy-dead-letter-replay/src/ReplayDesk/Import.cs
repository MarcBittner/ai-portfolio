using System.Globalization;
using System.Text.Json;

namespace ReplayDesk;

public sealed record DeskFile(string? Now, int? DuplicateDetectionMinutes, bool? FunctionChecksFirst,
    List<DeadLetterRow?>? DeadLetters, List<CarrierRow?>? CarrierRecords, List<LedgerRow?>? Ledger);
public sealed record DeadLetterRow(string? MessageId, string? SessionId, string? EnqueuedTimeUtc, int? DeliveryCount,
    string? DeadLetterReason, string? DeadLetterErrorDescription, Dictionary<string, JsonElement>? ApplicationProperties, JsonElement? Body);
public sealed record CarrierRow(string? Ref, string? Policy, int? Sequence, decimal? AnnualPremium, string? Effective);
public sealed record LedgerRow(string? Policy, int? Sequence, string? Type, string? Effective, decimal? AnnualPremium, decimal? Amount, bool? OutOfSequence);

/// <summary>Reads a visitor's own queue, carrier records and ledger. Every refusal names the row and the field.</summary>
public static class DeskImport
{
    public const int MaxMessages = 200, MaxRows = 1000;
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { WriteIndented = true, DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull, Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping };

    public static Workspace Read(string text, DateTimeOffset clock)
    {
        DeskFile f;
        try { f = JsonSerializer.Deserialize<DeskFile>(text, Json) ?? throw new DeskRefused("The text is empty."); }
        catch (JsonException e) { throw new DeskRefused($"This is not the expected JSON. Look at line {(e.LineNumber ?? 0) + 1}{(e.Path is { Length: > 2 } p ? $", field {p[2..]}" : "")}."); }

        var dead = f.DeadLetters ?? [];
        if (dead.Count == 0) throw new DeskRefused("deadLetters is empty. Give at least one message.");
        if (dead.Count > MaxMessages) throw new DeskRefused($"deadLetters has {dead.Count} messages. The limit is {MaxMessages}.");
        if ((f.CarrierRecords?.Count ?? 0) > MaxRows || (f.Ledger?.Count ?? 0) > MaxRows) throw new DeskRefused($"carrierRecords and ledger may have {MaxRows} rows each.");

        var now = f.Now is null ? clock : Time(f.Now, "now");
        var window = f.DuplicateDetectionMinutes ?? 10;
        if (window is < 0 or > 10080) throw new DeskRefused("duplicateDetectionMinutes must be from 0 (switched off) to 10080 (seven days).");
        var w = new Workspace(new Broker(TimeSpan.FromMinutes(window)) { Now = now }, new CarrierApi(), new Ledger()) { ChecksFirst = f.FunctionChecksFirst ?? false };

        for (var i = 0; i < dead.Count; i++)
        {
            var (at, d) = ($"deadLetters[{i}]", dead[i] ?? throw new DeskRefused($"deadLetters[{i}] is empty."));
            var enqueued = Time(d.EnqueuedTimeUtc, $"{at}.enqueuedTimeUtc");
            if (enqueued > now) throw new DeskRefused($"{at}.enqueuedTimeUtc is later than now ({now:yyyy-MM-dd HH:mm} UTC).");
            var body = d.Body is not { } b ? throw new DeskRefused($"{at}.body is missing.") : b.ValueKind == JsonValueKind.String ? b.GetString()! : JsonSerializer.Serialize(b, Json);
            if (body.Length > DeskActions.MaxBody) throw new DeskRefused($"{at}.body is longer than {DeskActions.MaxBody} characters.");
            w.Broker.AddDeadLetter(new(0, Text(d.MessageId, $"{at}.messageId"), Text(d.SessionId, $"{at}.sessionId"), enqueued, body,
                (d.ApplicationProperties ?? []).Take(50).ToDictionary(p => p.Key, p => Value(p.Value)), d.DeliveryCount ?? 0,
                Cut(d.DeadLetterReason), Cut(d.DeadLetterErrorDescription)));
        }

        foreach (var (row, i) in (f.CarrierRecords ?? []).Select((r, i) => (r, i)))
        {
            var (at, r) = ($"carrierRecords[{i}]", row ?? throw new DeskRefused($"carrierRecords[{i}] is empty."));
            var reference = Text(r.Ref, $"{at}.ref");
            if (w.Carrier.Records.Any(x => x.Ref == reference)) throw new DeskRefused($"{at}.ref {reference} is there twice.");
            w.Carrier.Records.Add(new(reference, Text(r.Policy, $"{at}.policy"), Number(r.Sequence, $"{at}.sequence"), Money(r.AnnualPremium, $"{at}.annualPremium"), Day(r.Effective, $"{at}.effective")));
        }

        foreach (var (row, i) in (f.Ledger ?? []).Select((r, i) => (r, i)))
        {
            var (at, r) = ($"ledger[{i}]", row ?? throw new DeskRefused($"ledger[{i}] is empty."));
            if (r.Type is null || !Enum.GetNames<TxnType>().Contains(r.Type)) throw new DeskRefused($"{at}.type must be NewBusiness, Endorsement or Cancellation.");
            var t = new PolicyTxn("", Text(r.Policy, $"{at}.policy"), Number(r.Sequence, $"{at}.sequence"), Enum.Parse<TxnType>(r.Type), Day(r.Effective, $"{at}.effective"), Money(r.AnnualPremium, $"{at}.annualPremium"), "");
            if ((t.Sequence == 1) != (t.Type == TxnType.NewBusiness)) throw new DeskRefused($"{at}: transaction 1 must be the NewBusiness one, and only that one.");
            if (w.Ledger.Find(t.Policy)?.Has(t.Sequence) == true) throw new DeskRefused($"{at}: {t.Policy} transaction {t.Sequence} is there twice.");
            try
            {
                var entry = r.OutOfSequence == true ? w.Ledger.BookOutOfSequence(t, "imported") : w.Ledger.Book(t, "imported");
                if (r.Amount is { } amount) w.Ledger.Find(t.Policy)!.Entries[^1] = entry with { Amount = amount };
            }
            catch (BookingRefused e) { throw new DeskRefused($"{at}: {e.Message} List the entries in the order they were booked, NewBusiness first."); }
        }
        w.Journal.Add($"Loaded: {dead.Count} dead letter(s), {w.Carrier.Records.Count} carrier record(s) and {f.Ledger?.Count ?? 0} ledger entries of your own.");
        return w;
    }

    public static string Write(Workspace w)
    {
        static JsonElement Raw(string body)
        {
            try { return JsonDocument.Parse(body).RootElement.Clone(); }
            catch (JsonException) { return JsonSerializer.SerializeToElement(body); }
        }
        return JsonSerializer.Serialize(new DeskFile(w.Broker.Now.UtcDateTime.ToString("yyyy-MM-ddTHH:mm:ssZ", CultureInfo.InvariantCulture), (int)w.Broker.DuplicateWindow.TotalMinutes, w.ChecksFirst,
            [.. w.Broker.DeadLetters.Select(d => new DeadLetterRow(d.MessageId, d.SessionId, d.Enqueued.UtcDateTime.ToString("yyyy-MM-ddTHH:mm:ssZ", CultureInfo.InvariantCulture), d.Deliveries, d.Reason, d.Description,
                d.Properties.Count == 0 ? null : d.Properties.ToDictionary(p => p.Key, p => JsonSerializer.SerializeToElement(p.Value)), Raw(d.Body)))],
            [.. w.Carrier.Records.Where(r => !r.Voided).Select(r => new CarrierRow(r.Ref, r.Policy, r.Sequence, r.AnnualPremium, r.Effective.ToString("yyyy-MM-dd")))],
            [.. w.Ledger.Accounts.SelectMany(a => a.Entries.Select(e => new LedgerRow(a.Policy, e.Sequence, e.Type.ToString(), e.Effective.ToString("yyyy-MM-dd"), e.AnnualPremium, e.Amount, e.OutOfSequence ? true : null)))]), Json);
    }

    private static string? Cut(string? s) => s is { Length: > 1000 } ? s[..1000] : s;
    private static object Value(JsonElement e) => e.ValueKind switch
    {
        JsonValueKind.True => true,
        JsonValueKind.False => false,
        JsonValueKind.Number => e.TryGetInt64(out var n) ? n : e.GetDouble(),
        JsonValueKind.String => e.GetString()!,
        _ => e.GetRawText()
    };
    private static string Text(string? s, string field) => s?.Trim() is { Length: > 0 and <= 128 } t ? t : throw new DeskRefused($"{field} must be a text of 1 to 128 characters.");
    private static int Number(int? n, string field) => n is >= 1 and <= 999 ? n.Value : throw new DeskRefused($"{field} must be a whole number from 1 to 999.");
    private static decimal Money(decimal? m, string field) => m is >= 0 and <= TxnReader.MaxPremium ? m.Value : throw new DeskRefused($"{field} must be a number from 0 to 50,000,000.");
    private static DateOnly Day(string? s, string field) => DateOnly.TryParseExact(s, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var d) && d.Year is >= 2000 and <= 2100 ? d : throw new DeskRefused($"{field} must be a date such as 2026-11-16.");
    private static DateTimeOffset Time(string? s, string field) => DateTimeOffset.TryParse(s, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out var t) && t.Year is >= 2000 and <= 2100 ? t.ToUniversalTime() : throw new DeskRefused($"{field} must be a time such as 2026-11-16T16:10:00Z.");
}
