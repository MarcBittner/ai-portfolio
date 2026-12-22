using System.Globalization;

namespace CutoverDesk.Domain;

public sealed record Voucher(string Number, string Vendor, string Tin, long Cents, DateOnly ServiceDate, DateOnly? PaidDate, string Fund, string Status)
{
    public string Amount => (Cents / 100m).ToString("N2", CultureInfo.InvariantCulture);
    public string MaskedTin => "*****" + Tin[^4..];
}

/// <summary>The 83-character record the mainframe batch job reads.</summary>
public static class FixedRecord
{
    public const int Length = 83;
    const string Unpaid = "9999-12-31";
    const string Positive = "{ABCDEFGHI";
    const string Negative = "}JKLMNOPQR";

    public static string Write(Voucher v)
    {
        var digits = Math.Abs(v.Cents).ToString("D11", CultureInfo.InvariantCulture);
        var sign = (v.Cents < 0 ? Negative : Positive)[digits[^1] - '0'];
        var line = v.Number.PadRight(8) + v.Vendor.PadRight(30) + v.Tin + digits[..^1] + sign
            + Iso(v.ServiceDate) + (v.PaidDate is { } p ? Iso(p) : Unpaid) + v.Fund + v.Status;
        if (line.Length != Length) throw new FormatException($"Record is {line.Length} characters, expected {Length}.");
        return line;
    }

    public static Voucher Read(string line)
    {
        if (line.Length != Length) throw new FormatException($"Record is {line.Length} characters, expected {Length}.");
        var amount = line.Substring(47, 11);
        var negative = Negative.IndexOf(amount[^1]);
        var last = negative >= 0 ? negative : Positive.IndexOf(amount[^1]);
        if (last < 0) throw new FormatException("Amount has no sign character.");
        var cents = long.Parse(amount[..^1] + last, CultureInfo.InvariantCulture);
        var paid = line.Substring(68, 10);
        return new Voucher(line[..8].TrimEnd(), line.Substring(8, 30).TrimEnd(), line.Substring(38, 9),
            negative >= 0 ? -cents : cents, Date(line.Substring(58, 10)),
            paid == Unpaid ? null : Date(paid), line.Substring(78, 4), line[82..]);
    }

    static string Iso(DateOnly d) => d.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
    static DateOnly Date(string s) => DateOnly.ParseExact(s, "yyyy-MM-dd", CultureInfo.InvariantCulture);
}
