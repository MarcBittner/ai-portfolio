namespace NotePicker.Api;

public record Account(
    int Id, string Company, string FirstName, string Role, string Rep, decimal AnnualValue,
    string Play, string Fact, int DaysSinceTouch, int? DaysSinceLetter,
    bool OptedOut, bool AddressVerified, bool OpenComplaint);

/// <summary>Past weeks: accounts that got a letter against accounts held back on purpose.</summary>
public record PlayHistory(string Play, int Mailed, int MailedMeetings, int Held, int HeldMeetings);

public record Ranked(Account Account, double Lift, decimal ExpectedAdded);

public record Blocked(Account Account, string Reason);

public static class Plays
{
    public static readonly IReadOnlyDictionary<string, string> Names = new Dictionary<string, string>
    {
        ["quote_stalled"] = "Quote went quiet",
        ["renewal_due"] = "Renewal coming up",
        ["lapsed"] = "Lapsed customer",
        ["quiet_deal"] = "Open deal, no reply",
    };
}

public static class Eligibility
{
    public const int LetterGapDays = 45;
    public const int RecentTouchDays = 5;

    // Order matters and matches usp_RankAccounts in Db/002_procs.sql.
    public static string? BlockReason(Account a) =>
        a.OptedOut ? "Asked not to be contacted"
        : a.OpenComplaint ? "Open complaint: customer service goes first"
        : !a.AddressVerified ? "Mailing address not verified"
        : a.DaysSinceLetter is < LetterGapDays ? "Got a letter in the last 45 days"
        : a.DaysSinceTouch < RecentTouchDays ? "A rep spoke with them this week"
        : null;
}
