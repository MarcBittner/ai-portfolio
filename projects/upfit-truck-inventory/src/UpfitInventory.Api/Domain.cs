namespace UpfitInventory.Api;

public record Chassis(string Stock, string Model, string Dealer, string City, int GvwrLb, int CurbLb, int CabToAxleIn, int Price);

public record Body(string Code, string Type, string Name, string Upfitter, int WeightLb, int MinCaIn, int MaxCaIn, int Price, int LeadWeeks);

public record Truck(Chassis Chassis, string Stage, string? BodyCode, int LastSequence, string? ReservedBy, int Version);

public record UpfitEvent(string EventId, string Stock, int Sequence, string Stage, string BodyCode);

public record FeedEntry(string EventId, string Stock, int Sequence, string Stage, string BodyCode, string Outcome, string Detail);

public record ReserveResult(bool Reserved, string Detail, Truck? Truck);

public static class Stages
{
    public const string Bare = "Bare chassis";
    public const string AtUpfitter = "At upfitter";
    public const string Ready = "Ready";
}

public record RuleSet(int CaToleranceIn = 0, bool CountBodyWeight = true, int CrewAndFuelLb = 500);

public record Fit(bool Fits, int PayloadLb, IReadOnlyList<string> Problems);

public static class FitRules
{
    public static readonly RuleSet Live = new();

    public static Fit Check(Chassis chassis, Body body, int neededPayloadLb, RuleSet? rules = null)
    {
        var r = rules ?? Live;
        var payload = chassis.GvwrLb - chassis.CurbLb - (r.CountBodyWeight ? body.WeightLb : 0) - r.CrewAndFuelLb;
        var problems = new List<string>();
        if (chassis.CabToAxleIn < body.MinCaIn - r.CaToleranceIn || chassis.CabToAxleIn > body.MaxCaIn + r.CaToleranceIn)
            problems.Add($"Cab-to-axle is {chassis.CabToAxleIn} in; this body needs {body.MinCaIn} to {body.MaxCaIn} in");
        if (payload <= 0)
            problems.Add($"Over GVWR by {-payload:N0} lb");
        else if (payload < neededPayloadLb)
            problems.Add($"Payload is {payload:N0} lb; {neededPayloadLb:N0} lb needed");
        return new Fit(problems.Count == 0, payload, problems);
    }
}
