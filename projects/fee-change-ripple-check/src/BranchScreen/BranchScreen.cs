using FeeChange.Contracts;

namespace FeeChange.BranchScreen;

public sealed class Screen : IBankProgram
{
    public string Key => "branch";
    public string Name => "Branch screen";
    public string Job => "Shows a teller the account and its fee, through the account service";

    // It asks the account service and never the database.
    public IReadOnlyList<string> Reads(Release release) => [];

    /// <summary>What this screen needs from the account service: a number that fits its box and a code it can name.</summary>
    public static string Show(AccountView view, ReasonCodes reasons)
    {
        if (view.Number.Length > AccountNumber.Current.Digits)
            throw new FormatException($"the account number box holds {AccountNumber.Current.Digits} digits, this one has {view.Number.Length}");
        if (!reasons.Labels.TryGetValue(view.ReasonCode, out var label))
            throw new FormatException($"the screen has no words for the reason \"{view.ReasonCode}\"");
        return $"{view.Number} · {label} · {view.AmountCents / 100m:0.00}";
    }
}
