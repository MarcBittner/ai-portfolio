namespace OfferDesk.Domain;

public enum ProgramKind { CustomerCash, FinanceCash, LeaseCash, SpecialApr, LeaseRate }
public enum DealType { Price, Finance, Lease }

public sealed record Incentive(
    string Id, ProgramKind Kind, decimal Value, int Term, decimal Residual,
    IReadOnlyList<string> Models, IReadOnlyList<int> Years, IReadOnlyList<string> Trims, IReadOnlyList<string> Regions,
    DateOnly Starts, DateOnly Ends, string Condition, IReadOnlyList<string> NotWith)
{
    public bool IsCash => Kind is ProgramKind.CustomerCash or ProgramKind.FinanceCash or ProgramKind.LeaseCash;

    public bool AppliesTo(DealType deal) => Kind switch
    {
        ProgramKind.CustomerCash => true,
        ProgramKind.FinanceCash or ProgramKind.SpecialApr => deal == DealType.Finance,
        _ => deal == DealType.Lease,
    };

    public bool ConflictsWith(Incentive other) => NotWith.Contains(other.Id) || other.NotWith.Contains(Id);
}

public sealed record Bulletin(
    decimal FloorPercent, decimal StandardApr, int FinanceTerm, int LeaseTerm, IReadOnlyList<Incentive> Programs);

public sealed record Dealer(string Id, string Name, string City, string Region);

public sealed record Vehicle(
    string DealerId, string Stock, string Vin, int Year, string Model, string Trim, decimal Msrp, decimal Price, bool Gone = false);

/// <summary>What a dealer site shows for one vehicle. All three numbers empty means "Call for price".</summary>
public sealed record OfferSheet(
    int? Price, int? Finance, int? Lease, string PriceTerms, string FinanceTerms, string LeaseTerms)
{
    public static readonly OfferSheet CallForPrice = new(null, null, null, "", "", "");
    public bool HasNumbers => Price is not null || Finance is not null || Lease is not null;
}

/// <summary>What the desk last confirmed on the site, and the last real numbers, which survive a take-down.</summary>
public sealed record LiveOffer(OfferSheet? Sheet, int? LastPrice, int? LastFinance, int? LastLease)
{
    public static readonly LiveOffer Nothing = new(null, null, null, null);
}

public enum ProgramUse { Used, Beaten, NeedsProof, DoesNotApply }
public sealed record ProgramNote(string Id, string What, ProgramUse Use, string Why);
public sealed record MathLine(string Label, string Amount);
public sealed record DealTrace(DealType Deal, int? Amount, IReadOnlyList<ProgramNote> Programs, IReadOnlyList<MathLine> Math);
public sealed record Evaluation(OfferSheet Sheet, IReadOnlyList<DealTrace> Deals, decimal LargestCash);

public enum HoldCode { BadVin, NoPrice, TwoDealers, BelowFloor, BigMove, LargeCash, NoSensibleNumber }
public sealed record Hold(HoldCode Code, string Why, bool CanApprove);

public enum RowState { Right, Ready, Held, Gone }
public enum LiveError { None, TooLow, TooHigh, FinePrint, NotShown }

public sealed record PlanRow(
    Vehicle Vehicle, RowState State, LiveError Error, OfferSheet? Live, OfferSheet Next,
    IReadOnlyList<Hold> Holds, bool TakeDown, string Fingerprint, string Reason);
