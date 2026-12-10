namespace MatterQa;

public record Person(string Id, string Name, string Role, string[] Groups);
public record Matter(string Id, string Name, string[] Groups, string[] Members);
public record Document(string Id, string MatterId, string Title, string[] Pages, string[]? OnlyPeople = null);
public record Wall(string Id, string MatterId, string PersonId, string Reason);

/// <summary>A made-up law firm. No real people, clients or matters.</summary>
public static class Corpus
{
    public static readonly Person[] People =
    [
        new("priya", "Priya Raman", "Partner, mergers", ["corporate"]),
        new("marcus", "Marcus Bell", "Associate, litigation", ["litigation", "corporate"]),
        new("lena", "Lena Ortiz", "Paralegal", ["corporate"]),
        new("sam", "Sam Okafor", "IT administrator", ["it-admins"]),
    ];

    public static readonly Matter[] Matters =
    [
        new("M-1041", "Orchard Foods: acquisition of Brightwell Packaging", ["corporate"], ["priya"]),
        new("M-2207", "Cedar Mills v. Brightwell Packaging (supply dispute)", ["litigation"], ["marcus"]),
        new("M-3310", "Orchard Foods: warehouse lease renewal", ["corporate"], []),
    ];

    // Marcus sits in the corporate group, so the group grant alone would let him into M-1041.
    public static readonly Wall[] InitialWalls =
    [
        new("W-1", "M-1041", "marcus", "Marcus acts against Brightwell in M-2207."),
    ];

    public static readonly Document[] Documents =
    [
        new("D-101", "M-1041", "Letter of intent",
        [
            "Letter of intent. Orchard Foods proposes to acquire all shares of Brightwell Packaging. The parties will negotiate exclusively until March 31.",
            "Price. The proposed purchase price for Brightwell Packaging is 48 million dollars, payable in cash at closing, subject to a working capital adjustment.",
            "Conditions. Closing requires approval by the Orchard Foods board and consent from Brightwell's two largest customers.",
        ]),
        new("D-102", "M-1041", "Diligence memo (privileged)",
        [
            "Privileged and confidential. This memo summarizes diligence findings on Brightwell Packaging for the partner team.",
            "Litigation exposure. We estimate the Cedar Mills supply claim against Brightwell could cost 6 million dollars and recommend a specific indemnity.",
        ], ["priya"]),
        new("D-201", "M-2207", "Complaint",
        [
            "Complaint. Cedar Mills alleges that Brightwell Packaging failed to deliver corrugated board under the master supply agreement.",
            "Damages. Cedar Mills claims damages of 4.2 million dollars for missed deliveries between June and September.",
        ]),
        new("D-202", "M-2207", "Deposition outline",
        [
            "Deposition outline for the Brightwell plant manager. Topics: delivery schedules, the June equipment failure and notice given to Cedar Mills.",
        ]),
        new("D-301", "M-3310", "Lease renewal term sheet",
        [
            "Lease renewal. Orchard Foods renews the Fresno warehouse lease for five years starting January 1.",
            "Rent. Base rent is 31,500 dollars per month with a 3 percent increase each year. The tenant keeps one option to renew.",
        ]),
    ];
}
