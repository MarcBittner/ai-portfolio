namespace SafeHandoff;

public static class Samples
{
    static List<Kind> Yes(params Kind[] k) => [.. k];

    public static List<Request> All() =>
    [
        new()
        {
            Id = "dez", Name = "Dez", Age = 19, County = "Alder", Phone = "555-0142", PhoneUse = PhoneUse.Mine, PartnerId = "rent-fund",
            Message = "hey so i aged out in march and ive been couch surfing since. i found a room but they want 600 for the deposit by friday. im 5 months pregnant so i cant keep sleeping on floors. i also got a court date, my old caseworker said dont tell anyone but idk if that matters. pls text dont call, my cousin picks up this phone",
            Agreed = { ["rent-fund"] = Yes(Kind.Name, Kind.Callback, Kind.Age, Kind.County, Kind.Need, Kind.Amount, Kind.Deadline, Kind.Housing) },
        },
        new()
        {
            Id = "rosa", Name = "Rosa", Age = 58, County = "Birch", Phone = "555-0117", PhoneUse = PhoneUse.Mine, PartnerId = "kin-closet",
            Message = "My two grandkids came to live with me last night, they are 3 and 7. The county placed them with me because of my daughter. I have one bed in this house. I need beds and a car seat by Monday. Milo takes seizure medicine and I am still learning how.",
            Agreed = { ["kin-closet"] = Yes(Kind.Name, Kind.Callback, Kind.County, Kind.Need, Kind.Children, Kind.Deadline) },
        },
        new()
        {
            Id = "tavi", Name = "Tavi", Age = 16, County = "Alder", Phone = "555-0168", PhoneUse = PhoneUse.Shared, PartnerId = "night-rooms",
            Message = "i need somewhere to sleep tonight. my stepdad said he will break my arm if i tell anyone what happens here. i got kicked out before but this time im not safe",
            Agreed = { ["night-rooms"] = Yes(Kind.Name, Kind.Callback, Kind.Age, Kind.County, Kind.Need, Kind.Housing, Kind.Deadline) },
        },
        new()
        {
            Id = "ilan", Name = "Ilan", Age = 17, County = "Cedar", Phone = "555-0193", PhoneUse = PhoneUse.Stopped, PartnerId = "campus-start",
            Message = "i start community college on monday and i need a laptop. my foster mom says the school should pay but they said no",
            Agreed = { ["campus-start"] = Yes(Kind.Name, Kind.Callback, Kind.Age, Kind.Need, Kind.School, Kind.Deadline) },
        },
    ];
}
