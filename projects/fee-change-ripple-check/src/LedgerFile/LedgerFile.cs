using FeeChange.Contracts;
using Npgsql;

namespace FeeChange.LedgerFile;

public sealed record LedgerEntry(string Date, string Account, string Reason, int AmountCents, string? LongAccount);

public sealed class LedgerWriter : IBankProgram
{
    public string Key => "ledger";
    public string Name => "Nightly ledger file";
    public string Job => "Sends each charge to the general ledger, the bank's main accounting book";

    public IReadOnlyList<string> Reads(Release release) => [Read(release.Layout)];

    private static string Read(LedgerLayout layout) =>
        layout.Fields.Any(f => f.Name == "account_long")
            ? "SELECT c.fee_date, c.account_no, c.reason, c.amount_cents, a.account_no_long FROM fee_charge c JOIN account a ON a.account_no = c.account_no"
            : "SELECT c.fee_date, c.account_no, c.reason, c.amount_cents FROM fee_charge c";

    public static async Task<string> Line(NpgsqlConnection db, LedgerLayout layout, string number)
    {
        var rows = await db.Query($"{Read(layout)} WHERE c.account_no = $1", r => new Dictionary<string, string>
        {
            ["date"] = r.GetFieldValue<DateOnly>(0).ToString("yyyyMMdd"),
            ["account"] = r.GetString(1),
            ["reason"] = r.GetString(2),
            ["amount"] = r.GetInt32(3).ToString("D9"),
            ["currency"] = "USD",
            ["account_long"] = r.FieldCount > 4 ? r.GetString(4) : "",
        }, number);
        return Format(layout, rows.Single());
    }

    // PadRight never cuts: a value longer than its column pushes every later column to the right.
    public static string Format(LedgerLayout layout, IReadOnlyDictionary<string, string> values) =>
        string.Concat(layout.Fields.Select(f => values[f.Name].PadRight(f.Width)));
}

/// <summary>The reading end of the file, as the general ledger runs it.</summary>
public static class LedgerLoader
{
    public static LedgerEntry Read(LoaderSpec spec, string line)
    {
        if (!spec.LineLengths.Contains(line.Length))
            throw new FormatException($"the line is {line.Length} characters long; the loader reads {string.Join(" or ", spec.LineLengths)}");
        var reason = line.Substring(18, 4).TrimEnd();
        if (!spec.Codes.Contains(reason))
            throw new FormatException($"\"{reason}\" is not a fee reason the loader knows");
        if (!int.TryParse(line.AsSpan(22, 9), out var amount))
            throw new FormatException("the amount column does not hold a number");
        return new(line[..8], line.Substring(8, 10).TrimEnd(), reason, amount,
            line.Length >= 46 ? line.Substring(34, 12).TrimEnd() : null);
    }
}
