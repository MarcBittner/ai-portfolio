namespace UpfitInventory.Api;

public record GoldenResult(string Case, bool Expected, bool Got, bool Passed);

public record Flip(string Stock, string Body, bool Before, bool After, int PayloadBeforeLb, int PayloadAfterLb);

public record Review(string Verdict, IReadOnlyList<GoldenResult> Golden, IReadOnlyList<Flip> Flips);

public static class RuleReview
{
    private record Golden(string Name, int GvwrLb, int CurbLb, int CaIn, string BodyCode, int NeededLb, bool Fits);

    // Answers an upfitter has signed off. A change that alters one of them does not merge.
    private static readonly Golden[] Cases =
    [
        new("9 ft service body on an 84 in chassis", 16500, 6900, 84, "SVC-108", 4000, true),
        new("9 ft service body on an 80 in chassis (too short)", 16500, 6900, 80, "SVC-108", 4000, false),
        new("Refrigerated box on a 4500 that needs 5,000 lb", 16500, 7000, 108, "RFR-14", 5000, false),
        new("Dump body on a 3500 that needs 3,000 lb", 12300, 6100, 60, "DMP-09", 3000, true),
        new("16 ft box on a 6500 that needs 10,000 lb", 25950, 9800, 120, "BOX-16", 10000, true),
    ];

    public static Review Run(RuleSet proposed, IReadOnlyList<Truck> trucks)
    {
        var golden = Cases.Select(g =>
        {
            var chassis = new Chassis("golden", "golden", "", "", g.GvwrLb, g.CurbLb, g.CaIn, 0);
            var got = FitRules.Check(chassis, Catalog.Body(g.BodyCode)!, g.NeededLb, proposed).Fits;
            return new GoldenResult(g.Name, g.Fits, got, got == g.Fits);
        }).ToList();
        var flips = (from t in trucks
                     from b in Catalog.Bodies
                     let before = FitRules.Check(t.Chassis, b, 0)
                     let after = FitRules.Check(t.Chassis, b, 0, proposed)
                     where before.Fits != after.Fits || (before.Fits && before.PayloadLb != after.PayloadLb)
                     orderby before.Fits == after.Fits, t.Chassis.Stock
                     select new Flip(t.Chassis.Stock, b.Name, before.Fits, after.Fits, before.PayloadLb, after.PayloadLb)).ToList();
        return new Review(golden.All(g => g.Passed) ? "Passes" : "Blocked", golden, flips);
    }
}
