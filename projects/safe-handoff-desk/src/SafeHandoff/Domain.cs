using System.Text.Json.Serialization;

namespace SafeHandoff;

[JsonConverter(typeof(JsonStringEnumConverter<Kind>))]
public enum Kind { Name, Callback, Age, County, Need, Amount, Deadline, Housing, Children, School, Care, Health, Justice, Immigration, Identity, Address, Safety }

[JsonConverter(typeof(JsonStringEnumConverter<PhoneUse>))]
public enum PhoneUse { Mine, Shared, Stopped }

[JsonConverter(typeof(JsonStringEnumConverter<Ruling>))]
public enum Ruling { Goes, Ask, Unclear, Held }

/// <summary>One thing read from the message. Value is a code from a closed list, never a sentence.</summary>
public sealed record Fact(Kind Kind, string Value, int Start, int Length, string Source = "rules");

public sealed record Partner(string Id, string Name, string Offers, string[] Needs, int MinAge, int MaxAge, string[] Counties, Kind[] Required, Kind[] Optional)
{
    public bool Uses(Kind k) => Required.Contains(k) || Optional.Contains(k);
}

/// <summary>What the model was allowed to add on top of the word rules, and the note it wrote.</summary>
public sealed class ModelRead
{
    public List<Fact> Facts { get; set; } = [];
    public bool SharedPhone { get; set; }
    public string Label { get; set; } = "";
    public List<string> Refused { get; set; } = [];
}

public sealed class Request
{
    public string Id { get; set; } = "";
    public string Name { get; set; } = "";
    public int Age { get; set; }
    public string County { get; set; } = "";
    public string Phone { get; set; } = "";
    public PhoneUse PhoneUse { get; set; }
    public string Message { get; set; } = "";
    public string PartnerId { get; set; } = "";
    /// <summary>What the person said yes to, kept per partner: a yes for one partner is no answer for another.</summary>
    public Dictionary<string, List<Kind>> Agreed { get; set; } = [];
    public Dictionary<Kind, string> Picked { get; set; } = [];
    /// <summary>What the person said when asked about a fact the message leaves out.</summary>
    public Dictionary<Kind, string> Answers { get; set; } = [];
    public bool Checked { get; set; }
    public ModelRead? Model { get; set; }
    public string? ModelNote { get; set; }
    public string? ModelNoteFor { get; set; }
    public string? ModelNoteHeld { get; set; }
    public string? ModelPrototypeEmail { get; set; }
    public string? ModelPrototypeText { get; set; }
    public string? ModelProblem { get; set; }
    public string? OwnNote { get; set; }
    /// <summary>A person read danger in the message that the rules and the model did not.</summary>
    public bool Stopped { get; set; }
    public DateTimeOffset? TakenAt { get; set; }

    public HashSet<Kind> AgreedNow => Agreed.TryGetValue(PartnerId, out var a) ? [.. a] : [];
}

public static class Registry
{
    public static readonly string[] Counties = ["Alder", "Birch", "Cedar"];

    public static readonly Partner[] Partners =
    [
        new("rent-fund", "Harbor Row Deposit Fund", "Room deposits and late rent", ["deposit", "rent"], 18, 24, ["Alder", "Birch"],
            [Kind.Name, Kind.Callback, Kind.Age, Kind.County, Kind.Need, Kind.Deadline], [Kind.Amount, Kind.Housing]),
        new("night-rooms", "Night Lamp Rooms", "A bed tonight, then a room", ["place_to_stay"], 16, 21, ["Alder", "Cedar"],
            [Kind.Name, Kind.Callback, Kind.Age, Kind.County, Kind.Need, Kind.Housing], [Kind.Deadline, Kind.Health]),
        new("kin-closet", "Kin Supply Closet", "Beds, car seats and clothes for relatives raising children", ["beds", "car_seat", "clothes"], 18, 99, ["Alder", "Birch", "Cedar"],
            [Kind.Name, Kind.Callback, Kind.County, Kind.Need, Kind.Children, Kind.Care], [Kind.Deadline]),
        new("campus-start", "Campus Start Office", "Laptops for a first term at college", ["laptop"], 18, 26, ["Alder", "Birch", "Cedar"],
            [Kind.Name, Kind.Callback, Kind.Age, Kind.Need, Kind.School], [Kind.Deadline]),
    ];

    public static Partner Get(string id) => Partners.First(p => p.Id == id);

    public static string? WhyNoFit(Partner p, Request r, IEnumerable<string> needs)
    {
        if (!needs.Any(p.Needs.Contains)) return $"{p.Name} does not offer what was asked for.";
        if (r.Age < p.MinAge || r.Age > p.MaxAge) return $"{p.Name} takes ages {p.MinAge} to {p.MaxAge}. {r.Name} is {r.Age}.";
        if (!p.Counties.Contains(r.County)) return $"{p.Name} does not work in {r.County} County.";
        return null;
    }
}
