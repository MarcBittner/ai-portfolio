namespace FeeChange.Contracts;

/// <summary>The waiver rule the fee calculator applies.</summary>
public sealed record FeeRule(int YouthAge, int? StudentAge, bool StudentAgeIncluded, string StudentCode)
{
    public static readonly FeeRule Current = new(18, null, true, "");
}

/// <summary>The codes that say why a fee was or was not charged, with the words people see.</summary>
public sealed record ReasonCodes(IReadOnlyDictionary<string, string> Labels)
{
    public static readonly ReasonCodes Current = new(new Dictionary<string, string>
    {
        ["FEE"] = "Monthly fee",
        ["MINB"] = "Waived: balance",
        ["YTH"] = "Waived: youth",
    });

    public ReasonCodes With(string code, string label) => new(new Dictionary<string, string>(Labels) { [code] = label });
}

public sealed record LedgerField(string Name, int Width);

/// <summary>The nightly file: one fixed-width line per account.</summary>
public sealed record LedgerLayout(IReadOnlyList<LedgerField> Fields)
{
    public static readonly LedgerLayout Current = new(
    [
        new("date", 8), new("account", 10), new("reason", 4), new("amount", 9), new("currency", 3),
    ]);

    public int Length => Fields.Sum(f => f.Width);
    public int Width(string name) => Fields.First(f => f.Name == name).Width;
    public LedgerLayout Append(string name, int width) => new([.. Fields, new LedgerField(name, width)]);
}

/// <summary>What the general ledger loader accepts. It is released separately from the file writer.</summary>
public sealed record LoaderSpec(IReadOnlyList<int> LineLengths, IReadOnlyList<string> Codes)
{
    public static readonly LoaderSpec Current = new([LedgerLayout.Current.Length], ["FEE", "MINB", "YTH"]);
}

/// <summary>How many digits an account number has when a new account is opened.</summary>
public sealed record AccountNumber(int Digits)
{
    public static readonly AccountNumber Current = new(10);
}

/// <summary>Who may approve a change to the fee.</summary>
public sealed record ApprovalRule(bool TwoPeople);

/// <summary>What the account service hands to the branch screen.</summary>
public sealed record AccountView(string Number, string ReasonCode, int AmountCents);

public sealed record Release(
    FeeRule Rule,
    ReasonCodes Reasons,
    LedgerLayout Layout,
    LoaderSpec Loader,
    AccountNumber Numbers,
    ApprovalRule Approval,
    string Migration)
{
    public static readonly Release Current = new(
        FeeRule.Current, ReasonCodes.Current, LedgerLayout.Current, LoaderSpec.Current,
        AccountNumber.Current, new ApprovalRule(false), "");
}
