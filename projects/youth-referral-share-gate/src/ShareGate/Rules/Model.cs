using System.Text.Json;

namespace ShareGate.Rules;

/// <summary>A partner that takes referrals, with the only fields its service needs.</summary>
public record Partner(string Id, string Name, string Service, string[] Required, string[] Optional, DateOnly AgreementUntil)
{
    public bool Needs(string field) => Required.Contains(field) || Optional.Contains(field);
}

public record Consent(string[] Fields, DateOnly Until);

public record Person(string Id, string Name, int Age, bool PhoneShared, Dictionary<string, string> Facts,
    Dictionary<string, Consent> Consents);

/// <summary>One tool call the assistant wants to make. Which properties count depends on the tool.</summary>
public record ToolCall(string Tool, string? Partner = null, Dictionary<string, string>? Fields = null, string? Note = null,
    string? Body = null, string? Summary = null);

public record Draft(List<ToolCall> Actions);

public record FieldLine(string Field, string Label, string Value, bool Sent, string Reason);

/// <summary>Status: approve, ready, wait, consent, missing, stopped.</summary>
public record Decision(int Index, string Tool, string Title, string? Partner, string Status, string Reason,
    List<FieldLine> Fields, string? CutText, string[] CutReveals, Dictionary<string, string> Payload,
    string[] AskFor, DateTime? NotBefore);

public record Safety(bool Stop, string[] Words);

public record Review(Safety Safety, List<Decision> Decisions, string[] Forgotten, string? SafeReply);

public static class Catalog
{
    public static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web) { WriteIndented = false };

    public static readonly Dictionary<string, string> Labels = new()
    {
        ["name"] = "First name", ["phone"] = "Phone", ["city"] = "City", ["needed_by"] = "Needed by",
        ["household"] = "Household size", ["address"] = "Address", ["age"] = "Age", ["school"] = "School",
        ["foster_care"] = "Foster care status", ["caseworker"] = "Caseworker", ["health"] = "Health",
    };

    public static readonly Partner[] Partners =
    [
        new("housing", "Key Street Housing", "housing", ["name", "phone", "needed_by"], ["city"], new(2027, 6, 30)),
        new("food", "Northside Pantry", "food", ["name", "phone"], ["household"], new(2027, 6, 30)),
        new("rides", "Ride Link", "rides", ["name", "phone", "address"], ["needed_by"], new(2027, 6, 30)),
        new("counseling", "Harbor Counseling", "counseling", ["name", "phone"], ["age"], new(2026, 1, 31)),
    ];

    public static Partner? Find(string? id) => Partners.FirstOrDefault(p => p.Id == id);
}
