namespace Underwriting.Api;

public sealed record Preset(string Id, string Label, string Description, SubmitRequest Application);

/// <summary>Made-up applicants. The fake providers key their data on the last four SSN digits.</summary>
public static class Presets
{
    public static readonly IReadOnlyList<Preset> All =
    [
        Make("clean", "Clean file", "Good credit, low debt, income checks out. Approved automatically.", "Jordan Sample", "900-00-0001"),
        Make("thin-file", "Thin credit file", "One credit account and no score. Sent to a person to decide.", "Riley Example", "900-00-0002"),
        Make("high-dti", "Too much debt", "Existing debts are too large for the income. Declined, with the reason.", "Morgan Testcase", "900-00-0003"),
        Make("bureau-outage", "Credit bureau down", "The credit bureau does not answer. Nothing is guessed: a person takes over.", "Avery Placeholder", "900-00-0004"),
        Make("identity-mismatch", "Identity mismatch", "The identity check disagrees with the application. A person has to look.", "Quinn Specimen", "900-00-0005"),
    ];

    static Preset Make(string id, string label, string description, string name, string ssn) =>
        new(id, label, description, new SubmitRequest(name, ssn, 1_800_000, 60, 2_200_000, 700_000));
}
