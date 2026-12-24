namespace OfferDesk.Domain;

public static class Vin
{
    const string Letters = "ABCDEFGHJKLMNPRSTUVWXYZ";
    const string LetterValues = "12345678123457923456789";
    static readonly int[] Weights = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2];

    public static bool IsValid(string vin) => vin.Length == 17 && vin.All(c => Value(c) >= 0) && CheckDigit(vin) == vin[8];

    public static char CheckDigit(string vin)
    {
        var rest = vin.Select((c, i) => Value(c) * Weights[i]).Sum() % 11;
        return rest == 10 ? 'X' : (char)('0' + rest);
    }

    static int Value(char c)
    {
        if (char.IsAsciiDigit(c)) return c - '0';
        var i = Letters.IndexOf(c);
        return i < 0 ? -1 : LetterValues[i] - '0';
    }
}
