namespace RequestDesk.Api.Domain;

public static class Seed
{
    public static List<ServiceRequest> Open(DateOnly today)
    {
        ServiceRequest R(int id, string who, string service, string ask, int ago, string[] required, params string[] signed) => new()
        {
            Id = id, Participant = who, Service = service, Ask = ask, Received = today.AddDays(-ago),
            Required = required, Signed = [.. signed], Audit = ["Request received"],
        };
        return
        [
            R(1, "Rosa Medina", "Home care hours", "Daughter asks for 6 more hours a week of help with bathing and meals.", 3,
                ["Primary care", "Nursing", "Social work"], "Primary care", "Nursing"),
            R(2, "Harold Kim", "Transportation", "Rides to a weekly family visit across town.", 4, ["Social work"]),
            R(3, "Lucille Grant", "Walker", "Asks for a rolling walker with a seat after two near falls.", 2,
                ["Primary care", "Physical therapy"], "Primary care"),
            R(4, "Ernest Boyd", "Day center days", "Wants to attend the day center three days a week instead of two.", 1,
                ["Nursing", "Social work"]),
            R(5, "Amalia Cruz", "Home-delivered meals", "Soft-food meals while recovering from dental work.", 0,
                ["Nursing", "Dietitian"]),
        ];
    }

    // Past requests received on every weekday over two weeks, used to compare old and new date rules.
    public static List<(int Id, DateOnly Received, bool Extended)> History(DateOnly today) =>
        Enumerable.Range(1, 14).Select(i => (1000 + i, today.AddDays(-10 - i), i % 5 == 0)).ToList();
}
