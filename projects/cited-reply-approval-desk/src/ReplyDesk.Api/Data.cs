namespace ReplyDesk;

public sealed record Passage(string Id, string Title, string Text);
public sealed record DraftSentence(string Text, string? Source);
public sealed record Case(string Id, string Title, string From, string Question, DraftSentence[] Draft);

// Everything here is invented.
public static class Data
{
    public static readonly Passage[] Passages =
    [
        new("export", "Exporting bookings", "You can export bookings as a CSV file from the Reports page. An export covers up to 12 months. Only account owners and managers can export."),
        new("cancel", "Cancelling a plan", "You can cancel your plan at any time in Settings, Billing. The plan stays active until the end of the paid month. Past months are not refunded."),
        new("reminders", "Text reminders", "Text reminders are sent 24 hours before a booking. Each plan includes 500 reminders a month. Extra reminders cost 4 cents each."),
        new("password", "Resetting a password", "Choose Forgot password on the sign-in page. The reset link works for 30 minutes."),
    ];

    public static readonly Case[] Cases =
    [
        new("export", "Export last year's bookings", "Dana (made up)", "Can I get all of last year's bookings into a spreadsheet?",
        [
            new("Thanks for writing.", null),
            new("You can export bookings as a CSV file from the Reports page.", "export"),
            new("An export covers up to 12 months.", "export"),
            new("Only account owners and managers can export.", "export"),
        ]),
        new("reminders", "What do extra reminders cost?", "Sam (made up)", "We will pass our reminder limit this month. What happens then?",
        [
            new("Thanks for writing.", null),
            new("Each plan includes 500 reminders a month.", "reminders"),
            new("Extra reminders cost 2 cents each.", "reminders"),
        ]),
        new("cancel", "Cancel and get money back", "Riley (made up)", "I want to cancel today. Do I get this month's money back?",
        [
            new("You can cancel your plan at any time in Settings, Billing.", "cancel"),
            new("We will refund the rest of this month to your card.", "cancel"),
        ]),
        new("sso", "Single sign-on", "Ira (made up)", "Does it work with our company's single sign-on?", []),
    ];

    public static Case? Find(string? id) => Cases.FirstOrDefault(c => c.Id == id);
}
