namespace PremiumDesk;

public enum Variant { Shipped, Quick, Design }

public static class Rules
{
    // <mileage:Shipped>
    public static decimal MileageShipped(int miles) =>
        miles < 7500 ? 0.90m : miles < 15000 ? 1.00m : 1.15m;
    // </mileage:Shipped>

    // <mileage:Quick>
    public static decimal MileageQuick(int miles) =>
        miles <= 7500 ? 0.90m : miles < 15000 ? 1.00m : 1.15m;
    // </mileage:Quick>

    // <mileage:Design>
    public static decimal MileageDesign(int miles) =>
        miles <= 7500 ? 0.90m : miles <= 15000 ? 1.00m : 1.15m;
    // </mileage:Design>

    // <payments:Shipped>
    public static decimal[] PaymentsShipped(decimal annual)
    {
        var monthly = Math.Round(annual / 12, 2);
        return Enumerable.Repeat(monthly, 12).ToArray();
    }
    // </payments:Shipped>

    // <payments:Quick>
    public static decimal[] PaymentsQuick(decimal annual)
    {
        var monthly = Math.Ceiling(annual / 12 * 100) / 100;
        return Enumerable.Repeat(monthly, 12).ToArray();
    }
    // </payments:Quick>

    // <payments:Design>
    public static decimal[] PaymentsDesign(decimal annual)
    {
        var monthly = Math.Floor(annual / 12 * 100) / 100;
        var payments = Enumerable.Repeat(monthly, 12).ToArray();
        payments[11] = annual - monthly * 11;
        return payments;
    }
    // </payments:Design>

    // <renewal:Shipped>
    public static DateOnly RenewalShipped(DateOnly start) =>
        new(start.Year + 1, start.Month, start.Day);
    // </renewal:Shipped>

    // <renewal:Quick>
    public static DateOnly RenewalQuick(DateOnly start) => start.AddDays(365);
    // </renewal:Quick>

    // <renewal:Design>
    public static DateOnly RenewalDesign(DateOnly start) => start.AddYears(1);
    // </renewal:Design>

    public static decimal Mileage(Variant v, int miles) => v switch
    {
        Variant.Shipped => MileageShipped(miles),
        Variant.Quick => MileageQuick(miles),
        _ => MileageDesign(miles),
    };

    public static decimal[] Payments(Variant v, decimal annual) => v switch
    {
        Variant.Shipped => PaymentsShipped(annual),
        Variant.Quick => PaymentsQuick(annual),
        _ => PaymentsDesign(annual),
    };

    public static DateOnly Renewal(Variant v, DateOnly start) => v switch
    {
        Variant.Shipped => RenewalShipped(start),
        Variant.Quick => RenewalQuick(start),
        _ => RenewalDesign(start),
    };

    public static string Source(string ticket, Variant v)
    {
        using var stream = typeof(Rules).Assembly.GetManifestResourceStream("Rules.cs")!;
        var lines = new StreamReader(stream).ReadToEnd().ReplaceLineEndings("\n").Split('\n');
        var from = Array.FindIndex(lines, l => l.Trim() == $"// <{ticket}:{v}>");
        var to = Array.FindIndex(lines, l => l.Trim() == $"// </{ticket}:{v}>");
        return string.Join("\n", lines[(from + 1)..to].Select(l => l.Length >= 4 ? l[4..] : l));
    }
}
