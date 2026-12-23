namespace FundAllocation;

public static class Sample
{
    public const string Fund = "Harbour Ridge Partners III (invented)";

    public static FundData Data() => new(
        [
            new("teachers", "Northfield Teachers Pension", 45_000_000m, 0.015m),
            new("endow", "Calder University Endowment", 30_000_000m, 0.0175m),
            new("insurer", "Brightwater Insurance", 25_000_000m, 0.0175m),
            new("family", "Okafor Family Office", 12_500_000m, 0.02m),
            new("sovereign", "Meridian State Fund", 60_000_000m, 0.0125m),
            new("foundation", "Lindqvist Foundation", 8_000_000m, 0.02m),
            new("gp", "General partner commitment", 4_500_000m, 0m),
        ],
        [
            new("q1", "Q1 2026 call", new(2026, 1, 1), new(2026, 3, 31), "Project Alder", 18_400_000m, 215_000m, []),
            new("q2", "Q2 2026 call", new(2026, 4, 1), new(2026, 6, 30), "Project Birch", 11_250_000m, 98_500m, ["sovereign"]),
            new("q3", "Q3 2026 call", new(2026, 7, 1), new(2026, 9, 30), "Project Cedar", 7_700_000m, 143_200m, []),
        ]);
}
