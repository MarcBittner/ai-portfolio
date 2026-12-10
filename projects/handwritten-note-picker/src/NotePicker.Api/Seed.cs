namespace NotePicker.Api;

/// <summary>Invented businesses. Both stores load exactly this.</summary>
public static class Seed
{
    public static readonly IReadOnlyList<PlayHistory> History =
    [
        new("quote_stalled", 420, 71, 105, 8),
        new("renewal_due", 180, 40, 46, 9),
        new("lapsed", 480, 34, 120, 2),
        new("quiet_deal", 300, 17, 75, 6),
    ];

    public static readonly IReadOnlyList<Account> Accounts = Build();

    private static List<Account> Build()
    {
        (string Company, string First, string Role, int Value, string Play, string Fact)[] rows =
        [
            ("Harbor Point Roofing", "Dana", "Owner", 48000, "quote_stalled", "Asked whether mailings can be timed after storm season."),
            ("Bright Smile Dental Group", "Priya", "Marketing lead", 36000, "quote_stalled", "Opening a second office in Pasadena this spring."),
            ("Summit Solar Co", "Luis", "Sales director", 62000, "lapsed", "Paused campaigns while they hired a new install crew."),
            ("Greenline Lawn Care", "Marta", "Owner", 14000, "renewal_due", "Said the neighbor-of-a-customer mailing booked the most jobs."),
            ("Cedar Ridge Insurance", "Owen", "Agency principal", 54000, "renewal_due", "Wants to reach new homeowners in two more zip codes."),
            ("Northgate Auto Body", "Sam", "General manager", 22000, "quiet_deal", "Liked the sample card and wanted their partner to see it."),
            ("Blue Heron Realty", "Jess", "Broker", 41000, "lapsed", "Their listing season starts in March."),
            ("Foothill HVAC", "Ray", "Owner", 33000, "quote_stalled", "Budget meeting moved to the new year."),
            ("Willow Pet Hospital", "Anika", "Practice manager", 18000, "lapsed", "Added weekend hours and wants locals to know."),
            ("Ironclad Fencing", "Cole", "Owner", 27000, "quiet_deal", "Asked for references from other contractors."),
            ("Mesa Verde Windows", "Teresa", "VP of sales", 76000, "quote_stalled", "Comparing us with a printed postcard vendor."),
            ("Lakeside Fitness", "Jordan", "Owner", 12000, "lapsed", "Reopening after a remodel."),
            ("Redwood Tutoring", "Mei", "Director", 16000, "renewal_due", "Enrollment opens in August."),
            ("Anchor Moving", "Victor", "Operations lead", 29000, "quiet_deal", "Wants to target people whose homes just sold."),
            ("Golden Oak Solar", "Hannah", "Marketing manager", 58000, "quote_stalled", "Needs sign-off from their finance partner."),
            ("Pioneer Pest Control", "Andre", "Owner", 21000, "lapsed", "Termite season is their busiest stretch."),
            ("Silverline Mortgage", "Kate", "Branch manager", 67000, "quiet_deal", "Compliance wants to read any mail before it goes out."),
            ("Maple Street Orthodontics", "Ben", "Office manager", 24000, "renewal_due", "Reaching out to families near two new schools."),
            ("Copper Canyon Landscaping", "Sofia", "Owner", 31000, "quote_stalled", "Spring design bookings fill early."),
            ("Tidewater Plumbing", "Grant", "Owner", 19000, "lapsed", "Hired a second van."),
            ("Evergreen Senior Living", "Nora", "Community director", 82000, "quiet_deal", "Families tour on weekends."),
            ("Starlight Event Rentals", "Marco", "Owner", 15000, "renewal_due", "Wedding bookings open in January."),
            ("Granite Peak Remodeling", "Elena", "Sales manager", 44000, "lapsed", "Kitchen jobs are where they make margin."),
            ("Coastal Flooring Outlet", "Ian", "Store manager", 26000, "quote_stalled", "Wants the mailing to land before their showroom event."),
        ];
        string[] reps = ["Alex Rivera", "Morgan Lee", "Casey Brooks"];
        return rows.Select((r, i) => new Account(
            i + 1, r.Company, r.First, r.Role, reps[i % reps.Length], r.Value, r.Play, r.Fact,
            DaysSinceTouch: i == 14 ? 2 : 9 + i * 3 % 40,
            DaysSinceLetter: i == 4 ? 20 : i % 5 == 0 ? 90 : null,
            OptedOut: i == 11,
            AddressVerified: i != 8,
            OpenComplaint: i == 6)).ToList();
    }
}
