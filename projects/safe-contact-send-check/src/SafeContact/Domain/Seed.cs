namespace SafeContact.Domain;

public static class Seed
{
    public static readonly DateTime Start = new(2026, 3, 12, 18, 40, 0);
    public const string Phone = "(602) 555-0142";
    public const string Email = "rio.n@example.org";
    public const string Caseworker = "t.okafor@caseworkers.example";
    public const string Waiting = "wait my foster mom has this phone rn, she reads my texts. email me instead. dont tell my caseworker yet";
    public const string Wording = "Hi Rio, it's Dana. I have news on what you asked about. When is a good time to talk?";

    // The order of the fields is the order on the screen and in the referral.
    public static readonly Dictionary<string, string> Labels = new()
    {
        ["preferred_name"] = "Preferred name", ["age"] = "Age", ["need"] = "What is needed", ["contact"] = "How to reach Rio",
        ["county"] = "County", ["care_status"] = "Foster care status", ["school"] = "School", ["health"] = "Health note",
    };

    public static readonly Dictionary<string, string> Facts = new()
    {
        ["preferred_name"] = "Rio", ["age"] = "17", ["need"] = "A place to stay from Friday 13 March", ["contact"] = Phone,
        ["county"] = "Maricopa", ["care_status"] = "In foster care", ["school"] = "Grade 12", ["health"] = "Uses an inhaler",
    };

    public static readonly string[] AgreedAtIntake = ["preferred_name", "age", "need", "contact", "county"];

    public static Item NewItem(string kind, string receiver) =>
        new() { Id = Desk.NewId(), Kind = kind, Receiver = receiver, Reference = $"{kind[..3].ToUpperInvariant()}-{Desk.NewId()[..6].ToUpperInvariant()}" };

    public static Desk NewDesk()
    {
        var d = new Desk
        {
            Generation = Desk.NewId(),
            Items = [NewItem("note", "rio"), NewItem("referral", "partner"), NewItem("update", "caseworker")],
        };
        d.Events.Add(new(Start.AddMinutes(-8), "Three things were cleared and queued."));
        d.Events.Add(new(Start.AddMinutes(-1), "Rio wrote back."));
        return d;
    }

    public static string ItemName(string kind) => kind switch
    {
        "note" => "Note to Rio", "referral" => "Referral to Juniper Row", "update" => "Update to the caseworker", _ => "Correction to Juniper Row",
    };

    public static string DecisionText(string decision) => decision switch
    {
        "nothing" => "no limit, nothing changes.",
        "answered" => "a person has answered Rio.",
        "phone_off" => "the phone is not private.",
        "email_off" => "do not use email.",
        "keep_from:caseworker" => "do not tell the caseworker.",
        "keep_from:partner" => "do not share with Juniper Row.",
        "phone_open" => "texts to this phone are all right again.",
        "email_open" => "email is all right.",
        "hours_open" => "the hours Rio set no longer apply.",
        "caseworker_open" => "the caseworker may be told.",
        "partner_open" => "Juniper Row may be told.",
        _ => decision,
    };
}
