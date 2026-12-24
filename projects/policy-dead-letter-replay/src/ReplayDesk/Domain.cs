using System.Globalization;
using System.Text.Json;

namespace ReplayDesk;

public enum TxnType { NewBusiness, Endorsement, Cancellation }

/// <summary>One numbered change to a policy. AnnualPremium is the yearly premium after the change.</summary>
public sealed record PolicyTxn(
    string Program, string Policy, int Sequence, TxnType Type, DateOnly Effective, decimal AnnualPremium, string State);

/// <summary>What could be read of a message body. Policy and Sequence are filled even when the rest is wrong.</summary>
public sealed record ReadResult(PolicyTxn? Txn, IReadOnlyList<string> Errors, string? Policy, int? Sequence);

public static class TxnReader
{
    public const decimal MaxPremium = 50_000_000m;

    private static readonly HashSet<string> States =
        [.. "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".Split(' ')];

    public static ReadResult Read(string body)
    {
        JsonDocument doc;
        try { doc = JsonDocument.Parse(body); }
        catch (JsonException e) { return new(null, [$"The body is not JSON (line {(e.LineNumber ?? 0) + 1})."], null, null); }
        using (doc)
        {
            if (doc.RootElement.ValueKind != JsonValueKind.Object)
                return new(null, ["The body must be one JSON object."], null, null);
            return Read(doc.RootElement);
        }
    }

    private static ReadResult Read(JsonElement o)
    {
        var errors = new List<string>();
        var program = Text(o, "program", 80, errors);
        var policy = Text(o, "policy", 40, errors);
        var state = Text(o, "state", 40, errors);
        if (state is not null && !States.Contains(state))
            errors.Add($"state is \"{state}\"; it must be a two-letter US code such as TX.");

        int? sequence = null;
        if (o.TryGetProperty("sequence", out var s) && s.ValueKind == JsonValueKind.Number && s.TryGetInt32(out var n) && n is >= 1 and <= 999) sequence = n;
        else errors.Add("sequence must be a whole number from 1 to 999.");

        TxnType? type = null;
        var typeText = Text(o, "type", 40, errors);
        if (typeText is not null)
        {
            if (Enum.GetNames<TxnType>().Contains(typeText)) type = Enum.Parse<TxnType>(typeText);
            else errors.Add($"type is \"{typeText}\"; it must be NewBusiness, Endorsement or Cancellation.");
        }

        DateOnly? effective = null;
        var dateText = Text(o, "effective", 40, errors);
        if (dateText is not null)
        {
            if (DateOnly.TryParseExact(dateText, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var d) && d.Year is >= 2000 and <= 2100) effective = d;
            else errors.Add($"effective is \"{dateText}\"; it must be a date such as 2026-11-16.");
        }

        decimal? premium = null;
        if (o.TryGetProperty("annualPremium", out var p) && p.ValueKind == JsonValueKind.Number && p.TryGetDecimal(out var amount) && amount is >= 0 and <= MaxPremium) premium = amount;
        else errors.Add("annualPremium must be a number from 0 to 50,000,000, without a currency sign.");

        if (type is not null && sequence is not null && (sequence == 1) != (type == TxnType.NewBusiness))
            errors.Add("Transaction 1 must be the NewBusiness one, and only that one.");
        if (type is not null && premium is not null && (premium == 0) != (type == TxnType.Cancellation))
            errors.Add("annualPremium must be 0 for a Cancellation and above 0 for the others.");

        return errors.Count > 0
            ? new(null, errors, policy, sequence)
            : new(new(program!, policy!, sequence!.Value, type!.Value, effective!.Value, premium!.Value, state!), errors, policy, sequence);
    }

    private static string? Text(JsonElement o, string name, int max, List<string> errors)
    {
        if (o.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String && v.GetString()!.Trim() is { Length: > 0 } t && t.Length <= max) return t;
        errors.Add($"{name} is missing or is not a text of at most {max} characters.");
        return null;
    }
}
