namespace ReleaseBoard;

/// <summary>Invented teams, people and work.</summary>
public static class Seed
{
    public static readonly IReadOnlyDictionary<string, string> Teams = new Dictionary<string, string>
    {
        ["filings"] = "State filings team",
        ["bureau"] = "Bureau monitoring team",
    };

    public static Board For(string team) => team == "bureau" ? Bureau() : Filings();

    static Board Filings() => new(
        "filings", "State filings 8.4", "January 15", 18, "Redeploy 8.3 and run the down script for the rate page tables",
        [
            new("priya", "Priya", ["api", "sql"], 14),
            new("marcus", "Marcus", ["angular"], 12),
            new("lena", "Lena", ["api"], 10),
            new("tomas", "Tomas", ["sql", "api"], 10),
            new("jo", "Jo", ["angular", "api"], 8),
        ],
        [
            new("F-101", "Objection letter due-date reminders by state", "product", "correspondence", "api", 6, 3, Reviewed: true),
            new("F-102", "Filing fee is wrong on multi-state filings", "defect", "fee rules", "sql", 4, 2),
            new("F-103", "Rate page version history per state", "product", "rate pages", "angular", 9, 4, Reviewed: true, Tested: true),
            new("F-104", "Read-only client reviewer role", "product", "access control", "api", 7, 3, Reviewed: true, Tested: true),
            new("F-105", "Electronic filing status sync", "product", "e-filing link", "api", 8, 4, Vendor: "the e-filing vendor's test system"),
            new("F-106", "Filing search is slow past 50,000 filings", "tech debt", "search", "sql", 5, 2, Reviewed: true, Tested: true),
            new("F-107", "Withdraw several filings at once", "product", "correspondence", "angular", 5, 2, CriteriaAgreed: false),
            new("F-108", "Move report export off the old Windows service", "modernization", "reporting", "api", 8, 3, Reviewed: true, Tested: true),
            new("F-109", "Filter the dashboard by line of business", "product", "rate pages", "angular", 4, 2),
            new("F-110", "Alert when a filing status sync fails", "support", "e-filing link", "api", 3, 1, DependsOn: "F-105"),
        ],
        [
            new("D-41", "F-101", "Reminder uses the server date, not the state's due date", "high"),
            new("D-42", "F-102", "Second state's fee is charged twice", "critical"),
            new("D-43", "F-103", "Version list is slow to open on large rate manuals", "medium"),
        ],
        [
            new("correspondence", ["Lena", "Jo"]),
            new("fee rules", ["Tomas"]),
            new("rate pages", ["Marcus", "Jo"]),
            new("access control", ["Priya"]),
            new("e-filing link", ["Priya"]),
            new("search", ["Tomas", "Priya"]),
            new("reporting", ["Lena"]),
        ]);

    static Board Bureau() => new(
        "bureau", "Bureau monitoring 3.2", "January 29", 8, "",
        [
            new("ana", "Ana", ["api", "sql"], 10),
            new("dev", "Devon", ["angular", "api"], 9),
        ],
        [
            new("B-201", "Import the new circular layout", "support", "circular import", "sql", 6, 3),
            new("B-202", "Email digest of circulars by state and line", "product", "notifications", "api", 5, 2),
            new("B-203", "Mark a circular as reviewed", "product", "review queue", "angular", 4, 2, Reviewed: true),
            new("B-204", "Replace the nightly import script", "modernization", "circular import", "api", 8, 3),
        ],
        [new("D-7", "B-201", "Circulars with two effective dates are dropped", "high")],
        [
            new("circular import", ["Ana"]),
            new("notifications", ["Ana", "Devon"]),
            new("review queue", ["Devon"]),
        ]);
}
