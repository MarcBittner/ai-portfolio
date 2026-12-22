namespace SquadDesk.Api;

public record Engineer(string Name, double PointsPerDay, string Goal, string GoalTag);

public record Story(
    string Id, string Title, string Domain, string Owner, int Points, string Status, string Tag,
    string[] Writes, string? Blocker = null, string? Unblock = null, string? Event = null);

public static class Seed
{
    public const int Sprint = 14;
    public const int Day = 6;
    public const int Length = 10;
    public const int PointsDone = 13;

    public static readonly Dictionary<string, string[]> Domains = new()
    {
        ["Intake"] = ["intake_request"],
        ["Eligibility"] = ["leave_balance", "rule_version"],
        ["Cases"] = ["leave_case", "determination"],
        ["Accommodations"] = ["accommodation_request"],
        ["Notices"] = ["notice"],
    };

    public static readonly Engineer[] Engineers =
    [
        new("Priya", 1.25, "Own a design decision that spans two domains", "design"),
        new("Marcus", 1.0, "Get confident with the leave rules", "rules"),
        new("Dana", 1.5, "Lead a feature that needs Product decisions", "product"),
        new("Luis", 1.0, "Ship something employees see", "employee"),
        new("Mei", 0.75, "Take a compliance feature end to end", "compliance"),
    ];

    public static List<Story> Stories() =>
    [
        new("LV-201", "Apply the new state paid-leave weeks without changing past decisions", "Eligibility", "Priya", 3, "In progress", "design", ["rule_version"]),
        new("LV-202", "Count intermittent leave hours against the balance", "Eligibility", "Priya", 3, "Not started", "rules", ["leave_balance"]),
        new("LV-203", "Record each step of the accommodation interactive process", "Accommodations", "Marcus", 3, "In progress", "compliance", ["accommodation_request"]),
        new("LV-204", "Remind employees before medical certification is due", "Notices", "Marcus", 2, "Not started", "compliance", ["notice", "leave_case"], Event: "CertificationReminderSent"),
        new("LV-205", "Handle spouses who work for the same employer", "Intake", "Dana", 5, "Blocked", "product", ["intake_request"],
            "Product has not decided whether spouses share the weeks", "Get the product decision"),
        new("LV-206", "Audit trail for every change to a determination", "Cases", "Dana", 3, "Not started", "compliance", ["determination"]),
        new("LV-207", "Replace the nightly balance recalculation", "Eligibility", "Luis", 5, "Blocked", "design", ["leave_balance"],
            "Waiting on the platform team for read replica access", "Escalate for replica access"),
        new("LV-208", "Send the leave approval notice in Spanish", "Notices", "Mei", 2, "Not started", "employee", ["notice"]),
        new("LV-209", "Export open cases for an employer audit", "Cases", "Mei", 2, "In progress", "compliance", ["leave_case"]),
    ];
}
