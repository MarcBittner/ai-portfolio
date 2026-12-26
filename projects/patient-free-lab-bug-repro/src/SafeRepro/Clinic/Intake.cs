using System.Globalization;

namespace SafeRepro.Clinic;

/// <summary>Files a lab result: label for the tube, time in UTC, age, and a flag for each value.</summary>
public static class Intake
{
    private static readonly TimeZoneInfo Clinic = TimeZoneInfo.FindSystemTimeZoneById("America/New_York");

    public static Filed File(Hl7 message)
    {
        var label = Label(message["PID-5.1"], message["PID-5.2"], message["PID-3.1"]);
        var collected = CollectedUtc(message["OBR-7"]);
        var age = AgeOn(message["PID-7"], message["OBR-7"]);
        var rows = message.Rows("OBX").Select(row => Row(row, age)).ToList();
        return new Filed(label, collected, age, rows);
    }

    private static string Label(string family, string given, string chart)
    {
        // The label printer has 30 columns for the name.
        var name = $"{family}, {given}";
        return name + new string(' ', 30 - name.Length) + chart;
    }

    private static DateTime CollectedUtc(string stamp)
    {
        var local = Time(stamp, "yyyyMMddHHmm");
        return TimeZoneInfo.ConvertTimeToUtc(local, Clinic);
    }

    private static int AgeOn(string birth, string stamp)
    {
        var born = Time(birth, "yyyyMMdd");
        var day = Time(stamp, "yyyyMMddHHmm").Date;
        var birthday = new DateTime(day.Year, born.Month, born.Day);
        return day.Year - born.Year - (birthday > day ? 1 : 0);
    }

    private static ResultRow Row(Func<string, string> row, int age)
    {
        var value = decimal.Parse(row("5"), CultureInfo.InvariantCulture);
        var adult = age > 18;
        var range = Ranges.For(row("3.1"), adult) ?? Ranges.Read(row("7"));
        var flag = range is null ? "" : value > range.High ? "H" : value < range.Low ? "L" : "N";
        return new ResultRow(row("3.2"), row("5"), row("6"), flag);
    }

    private static DateTime Time(string text, string format) =>
        DateTime.ParseExact(text.Length > format.Length ? text[..format.Length] : text, format, CultureInfo.InvariantCulture);
}
