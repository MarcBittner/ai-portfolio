using System.Buffers.Binary;
using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;

namespace SliceCutover.Domain;

public enum Db2Type { SmallInt, Integer, Decimal, Char, VarChar, Date }

public sealed record Db2Column(string Name, Db2Type Type, int Length = 0, int Scale = 0)
{
    public bool Numeric => Type is Db2Type.SmallInt or Db2Type.Integer or Db2Type.Decimal;

    public string Ddl => Type switch
    {
        Db2Type.Decimal => $"DECIMAL({Length},{Scale})",
        Db2Type.Char => $"CHAR({Length})",
        Db2Type.VarChar => $"VARCHAR({Length})",
        _ => Type.ToString().ToUpperInvariant(),
    };
}

/// <summary>What a DB2 column can hold: ranges, packed decimals and single-byte EBCDIC (CCSID 37).</summary>
public static partial class Db2
{
    static readonly Encoding Ebcdic = CreateEbcdic();

    static Encoding CreateEbcdic()
    {
        Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
        return Encoding.GetEncoding(37, EncoderFallback.ExceptionFallback, DecoderFallback.ExceptionFallback);
    }

    [GeneratedRegex(@"^\s*(\w{1,30})\s+(SMALLINT|INTEGER|INT|DATE|DECIMAL|DEC|CHAR|VARCHAR)\s*(?:\(\s*(\d{1,5})\s*(?:,\s*(\d{1,2})\s*)?\))?\s*(?:NOT\s+NULL)?\s*$", RegexOptions.IgnoreCase)]
    private static partial Regex ColumnPattern();

    [GeneratedRegex(@",(?![^(]*\))|[\r\n]+")]
    private static partial Regex Separator();

    public static IReadOnlyList<Db2Column> ParseColumns(string ddl)
    {
        var columns = new List<Db2Column>();
        foreach (var part in Separator().Split(ddl ?? "").Where(p => p.Trim().Length > 0))
        {
            var m = ColumnPattern().Match(part);
            if (!m.Success) throw new InputError($"Cannot read the column \"{Short(part.Trim())}\". Write it like: amount DECIMAL(7,2).");
            var length = m.Groups[3].Success ? int.Parse(m.Groups[3].Value) : 0;
            var scale = m.Groups[4].Success ? int.Parse(m.Groups[4].Value) : 0;
            var type = m.Groups[2].Value.ToUpperInvariant() switch
            {
                "SMALLINT" => Db2Type.SmallInt,
                "INT" or "INTEGER" => Db2Type.Integer,
                "DATE" => Db2Type.Date,
                "CHAR" => Db2Type.Char,
                "VARCHAR" => Db2Type.VarChar,
                _ => Db2Type.Decimal,
            };
            var ok = type switch
            {
                Db2Type.Decimal => length is >= 1 and <= 28 && scale <= length,
                Db2Type.Char => length is >= 1 and <= 255 && !m.Groups[4].Success,
                Db2Type.VarChar => length is >= 1 and <= 32704 && !m.Groups[4].Success,
                _ => !m.Groups[3].Success,
            };
            if (!ok) throw new InputError($"The size in \"{Short(part.Trim())}\" is not one this check can use.");
            var name = m.Groups[1].Value;
            if (columns.Any(c => c.Name.Equals(name, StringComparison.OrdinalIgnoreCase)))
                throw new InputError($"The column {name} is listed twice.");
            columns.Add(new(name, type, length, scale));
        }
        return columns.Count > 0 ? columns : throw new InputError("List at least one column of the old table.");
    }

    public static string? WhyNotFit(Db2Column c, string value)
    {
        if (c.Type is Db2Type.Char or Db2Type.VarChar)
        {
            foreach (var rune in value.EnumerateRunes())
                if (!HasEbcdic(rune)) return $"{c.Name} holds \"{rune}\", which is not in the old character set (CCSID 37)";
            return value.TrimEnd(' ').Length > c.Length ? $"{c.Name} has {value.TrimEnd(' ').Length} characters, {c.Ddl} holds {c.Length}" : null;
        }
        if (c.Type == Db2Type.Date)
            return DateOnly.TryParseExact(value, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out _)
                ? null : $"{c.Name} \"{Short(value)}\" is not a date like 2026-09-01";
        if (Number(value) is not { } n) return $"{c.Name} \"{Short(value)}\" is not a number";
        if (c.Type == Db2Type.Decimal)
        {
            var whole = c.Length - c.Scale;
            if (decimal.Round(n, Math.Min(c.Scale, 28), MidpointRounding.ToZero) != n) return $"{c.Name} {value} needs more than {c.Scale} decimals, {c.Ddl} would cut it";
            return Math.Abs(decimal.Truncate(n)) > MaxWhole(whole) ? $"{c.Name} {value} is too large, {c.Ddl} holds {whole} digits before the point" : null;
        }
        if (decimal.Truncate(n) != n) return $"{c.Name} {value} is not a whole number, {c.Ddl} would cut it";
        var max = c.Type == Db2Type.SmallInt ? short.MaxValue : int.MaxValue;
        return n > max || n < -(decimal)max - 1 ? $"{c.Name} {value} is outside what {c.Ddl} holds, up to {max}" : null;
    }

    public static byte[] Encode(Db2Column c, string value)
    {
        if (WhyNotFit(c, value) is { } why) throw new InputError(why);
        switch (c.Type)
        {
            case Db2Type.SmallInt:
                var two = new byte[2];
                BinaryPrimitives.WriteInt16BigEndian(two, (short)Number(value)!.Value);
                return two;
            case Db2Type.Integer:
                var four = new byte[4];
                BinaryPrimitives.WriteInt32BigEndian(four, (int)Number(value)!.Value);
                return four;
            case Db2Type.Decimal:
                var n = Number(value)!.Value;
                var digits = Math.Abs(n).ToString("F" + c.Scale, CultureInfo.InvariantCulture).Replace(".", "");
                var nibbles = digits.TrimStart('0').PadLeft(c.Length | 1, '0') + (n < 0 ? "D" : "C");
                return Convert.FromHexString(nibbles);
            case Db2Type.Char:
                return Ebcdic.GetBytes(value.TrimEnd(' ').PadRight(c.Length));
            default:
                return Ebcdic.GetBytes(value);
        }
    }

    public static string Decode(Db2Column c, byte[] bytes)
    {
        switch (c.Type)
        {
            case Db2Type.SmallInt: return BinaryPrimitives.ReadInt16BigEndian(bytes).ToString(CultureInfo.InvariantCulture);
            case Db2Type.Integer: return BinaryPrimitives.ReadInt32BigEndian(bytes).ToString(CultureInfo.InvariantCulture);
            case Db2Type.Decimal:
                var hex = Convert.ToHexString(bytes);
                var whole = decimal.Parse(hex[..^1], CultureInfo.InvariantCulture);
                for (var i = 0; i < c.Scale; i++) whole /= 10;
                return (hex[^1] == 'D' ? -whole : whole).ToString("F" + c.Scale, CultureInfo.InvariantCulture);
            default: return Ebcdic.GetString(bytes).TrimEnd(' ');
        }
    }

    public static bool Same(Db2Column c, string a, string b)
        => c.Numeric && Number(a) is { } x && Number(b) is { } y ? x == y : a.TrimEnd(' ') == b.TrimEnd(' ');

    public static decimal? Number(string value)
        => decimal.TryParse(value, NumberStyles.AllowLeadingSign | NumberStyles.AllowDecimalPoint | NumberStyles.AllowLeadingWhite | NumberStyles.AllowTrailingWhite,
            CultureInfo.InvariantCulture, out var n) ? n : null;

    static decimal MaxWhole(int digits)
    {
        var max = 0m;
        for (var i = 0; i < digits; i++) max = max * 10 + 9;
        return max;
    }

    static bool HasEbcdic(Rune rune)
    {
        if (Rune.IsControl(rune)) return false;
        try { return Ebcdic.GetByteCount(rune.ToString()) == 1; }
        catch (EncoderFallbackException) { return false; }
    }

    static string Short(string s) => s.Length > 40 ? s[..40] + "..." : s;
}
