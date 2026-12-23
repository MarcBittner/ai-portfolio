using System.Text.RegularExpressions;

namespace CardCustody.Api;

public enum CardAction { Receive, Dispatch, CheckIn, Destroy }

public record CardState(string Serial, string Status, int? LocationId, int? TransferId, string? Location);

public static partial class Rules
{
    public const int MaxScan = 200;

    [GeneratedRegex("^PC-[0-9]{6}$")]
    private static partial Regex SerialPattern();

    public static string Normalize(string raw) => raw.Trim().ToUpperInvariant();

    /// <summary>Why this barcode cannot take part in the action, or null when it can.</summary>
    public static string? Problem(CardAction action, string serial, CardState? card, int locationId, int? transferId = null)
    {
        if (!SerialPattern().IsMatch(serial)) return "not a card stock barcode (expected PC- and six digits)";
        if (card is null) return action == CardAction.Receive ? null : "never received into stock";
        if (card.Status == "destroyed") return "already destroyed";
        switch (action)
        {
            case CardAction.Receive:
                if (card.Status == "missing") return null;
                return card.Status == "in_transit" ? "in transit: check in its transfer instead" : $"already in stock at {card.Location}";
            case CardAction.CheckIn:
                return card.Status == "in_transit" && card.TransferId == transferId ? null : "not part of this transfer";
            default:
                if (card.Status == "in_transit") return "in transit, not here";
                if (card.Status == "missing") return "reported missing: receive it again first";
                return card.LocationId == locationId ? null : $"held at {card.Location}, not here";
        }
    }
}
