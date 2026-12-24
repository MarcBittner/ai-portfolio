using SliceCutover.Storage;

namespace SliceCutover.Domain;

public static class Sample
{
    public static readonly IReadOnlyDictionary<string, string> Campuses = new Dictionary<string, string>
    {
        ["EAST"] = "Eastmere College", ["HARP"] = "Harrow Point Community College", ["TAMS"] = "Tamsin Valley College",
    };

    static readonly int[] Annual = [3200, 1850, 2600, 4100, 2950, 3600, 1400, 2250, 4400, 3130, 2000, 1760, 2800, 3900, 2100, 4600, 2380, 3340, 1980, 2720, 4250, 1620, 3050, 2540];
    static readonly int[] Credits = [12, 15, 7, 12, 6, 12, 9, 2, 12, 5, 14, 12, 11, 12, 1, 12, 8, 13, 12, 4, 12, 2, 10, 12];

    public static IReadOnlyList<CertRow> Rows() => [.. Annual.Select((annual, i) => new CertRow(
        StudentId(i), Campuses.Keys.ElementAt(i % 3), annual, "C", Credits[i],
        Award.TermAmount(annual, Credits[i], "C", Arithmetic.LikeOldProgram), "", 1, "CERT020"))];

    public static string StudentId(int i) => $"S{20410 + i * 37:00000000}";
}
