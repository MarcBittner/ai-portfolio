using Web;

namespace Router.Tests;

// Tesseract is a program on the machine, not a package; without it these are skipped and say so.
public sealed class NeedsTesseractAttribute : FactAttribute
{
    public NeedsTesseractAttribute()
    {
        var paths = (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator);
        if (!paths.Any(p => File.Exists(Path.Combine(p, "tesseract")))) Skip = "tesseract is not installed";
    }
}

public class OcrTests
{
    internal static string Drawing(string name) =>
        Path.Combine(AppContext.BaseDirectory, "wwwroot", "drawings", name);

    private static readonly List<int> RowLines = Enumerable.Range(0, 14).Select(i => 80 + 40 * i).ToList();
    private static readonly List<int> ColumnLines = [30, 150, 380, 540, 710, 900];

    private static IReadOnlyList<Row> Read(params Word[][] readings) =>
        ScheduleReader.Rows([.. readings[0]], [.. readings[1]], RowLines, ColumnLines, 0, 930, 640);

    private static Word[] Width(string text, double confidence) =>
        [new Word("S-1", 90, 90, 140), new Word(text, confidence, 460, 140)];

    [Theory]
    [InlineData("24", 96, "24", 95, 24)]
    [InlineData("24", 96, "21", 95, null)] // the two readings differ
    [InlineData("24", 96, "24", 40, null)] // one is not confident
    [InlineData("23", 96, "23", 96, null)] // not a catalog size
    public void A_size_is_used_only_when_both_readings_are_sure_and_it_is_in_the_catalog(
        string first, double a, string second, double b, int? used) =>
        Assert.Equal(used, Read(Width(first, a), Width(second, b))[0].Fields[0].Value);

    [NeedsTesseract]
    public void Every_size_of_a_clean_drawing_is_read_as_it_was_drawn()
    {
        var read = ScheduleReader.Read(Drawing("schedule-A-clean.png"))
            .ToDictionary(r => r.Tag, r => r.Fields.Select(f => f.Value).ToArray());
        Assert.Equal([24, 10], read["S-1"]);
        Assert.Equal([16, 8], read["S-3"]);
        Assert.Equal([3], read["D-3"]);
        Assert.Equal([1], read["C-4"]);
        Assert.All(read.Values, values => Assert.All(values, v => Assert.NotNull(v)));
    }

    [NeedsTesseract]
    public void On_a_smudged_scan_the_smeared_sizes_are_held_back_and_none_is_wrong()
    {
        var clean = ScheduleReader.Read(Drawing("schedule-A-clean.png")).SelectMany(r => r.Fields).ToList();
        var poor = ScheduleReader.Read(Drawing("schedule-A-smudged.png")).SelectMany(r => r.Fields).ToList();
        Assert.Contains(poor, f => f.Value is null);
        Assert.All(poor.Zip(clean), pair => Assert.True(pair.First.Value is null || pair.First.Value == pair.Second.Value));
    }
}
