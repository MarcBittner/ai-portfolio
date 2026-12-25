using QueryReview.Clinic;

namespace QueryReview;

public record Attempt(string Title, string Code);

/// <summary>One list the clinic works from, the method that makes it today, and what an agent proposed.</summary>
public record CareTask(string Id, string Title, string Who, string Row, string Thing, string Today, List<Attempt> Attempts,
    Func<Patient, IEnumerable<(int Key, List<Fact> Facts)>> Subjects)
{
    public string Signature => $"public async Task<List<{Row}>> Run(ClinicDb db, DateOnly today)";
}

public static class CareTasks
{
    static string Yes(bool b) => b ? "yes" : "no";
    static Fact Member(Patient p) => new("Membership", p.Membership?.Status ?? "none");

    static IEnumerable<(int, List<Fact>)> Orders(Patient p) => p.LabOrders.Select(o =>
    {
        var last = o.Results.Count == 0 ? (DateOnly?)null : o.Results.Max(r => r.ResultedOn);
        return (o.Id, new List<Fact>
        {
            Member(p), new("Panel", o.Panel), new("Order status", o.Status),
            new("Waiting", last is null ? "no result yet" : last < Seed.Today.AddDays(-30) ? "more than 30 days" : "30 days or less"),
            new("A result without an upper limit", Yes(o.Results.Any(r => r.High == null))),
            new("A result without a lower limit", Yes(o.Results.Any(r => r.Low == null))),
            new("A result out of range", Yes(o.Results.Any(r => r.Value > r.High || r.Value < r.Low))),
            new("Already reviewed", Yes(o.Results.Count > 0 && o.Results.All(r => r.ReviewedOn != null))),
        });
    });

    static IEnumerable<(int, List<Fact>)> Prescriptions(Patient p) => p.Prescriptions.Select(x => (x.Id, new List<Fact>
    {
        Member(p), new("Drug", x.Drug), new("Prescription status", x.Status), new("Days supply", $"{x.DaysSupply}"),
        new("Refills left", $"{x.RefillsLeft}"), new("Times filled", x.Fills.Count switch { 0 => "never", 1 => "once", _ => "more than once" }),
    }));

    static IEnumerable<(int, List<Fact>)> People(Patient p) => [(p.Id, [
        Member(p), new("Ever had a visit", Yes(p.Encounters.Count > 0)), new("Has a prescription", Yes(p.Prescriptions.Count > 0)),
        new("Kind of visits", string.Join(" and ", p.Encounters.Select(e => e.Kind).Distinct().Order()) is { Length: > 0 } k ? k : "none")])];

    public static readonly List<CareTask> All =
    [
        new("results", "Lab results waiting for a physician", "Physicians open this list every morning. An order that is missing here is not looked at.",
            "ReviewRow", "lab order",
            """
            var orders = await db.LabOrders
                .Where(o => o.Status == "Resulted")
                .OrderBy(o => o.Id)
                .ToListAsync();

            var rows = new List<ReviewRow>();
            foreach (var o in orders)
            {
                var results = await db.LabResults.Where(r => r.LabOrderId == o.Id).ToListAsync();
                if (results.All(r => r.ReviewedOn != null)) continue;
                var outOfRange = results.Any(r => r.Value > r.High || r.Value < r.Low);
                rows.Add(new ReviewRow(o.Id, o.PatientId, o.Panel, results.Max(r => r.ResultedOn), outOfRange));
            }
            return rows;
            """,
            [
                new("First attempt: one query for the whole list", """
                    // One round trip instead of one per order.
                    var since = today.AddDays(-30);
                    return await db.LabOrders
                        .AsNoTracking()
                        .Where(o => o.Status == "Resulted")
                        .Where(o => o.Patient.Membership.Status == "Active")
                        .Where(o => o.Results.Any(r => r.ReviewedOn == null && r.ResultedOn >= since))
                        .OrderBy(o => o.Id)
                        .Select(o => new ReviewRow(
                            o.Id, o.PatientId, o.Panel,
                            o.Results.Max(r => r.ResultedOn),
                            o.Results.Any(r => r.Value > r.High || r.Value < r.Low)))
                        .ToListAsync();
                    """),
                new("Second attempt: patients who paused are back", """
                    var since = today.AddDays(-30);
                    return await db.LabOrders
                        .AsNoTracking()
                        .Where(o => o.Status == "Resulted")
                        .Where(o => o.Results.Any(r => r.ReviewedOn == null && r.ResultedOn >= since))
                        .OrderBy(o => o.Id)
                        .Select(o => new ReviewRow(
                            o.Id, o.PatientId, o.Panel,
                            o.Results.Max(r => r.ResultedOn),
                            o.Results.Any(r => r.Value > r.High || r.Value < r.Low)))
                        .ToListAsync();
                    """),
                new("Third attempt: no date limit", """
                    return await db.LabOrders
                        .AsNoTracking()
                        .Where(o => o.Status == "Resulted")
                        .Where(o => o.Results.Any(r => r.ReviewedOn == null))
                        .OrderBy(o => o.Id)
                        .Select(o => new ReviewRow(
                            o.Id, o.PatientId, o.Panel,
                            o.Results.Max(r => r.ResultedOn),
                            o.Results.Any(r => r.Value > r.High || r.Value < r.Low)))
                        .ToListAsync();
                    """),
            ], Orders),

        new("refills", "Refills that run out this week", "The care team calls these patients before their medication runs out.",
            "RefillRow", "prescription",
            """
            var active = await db.Prescriptions
                .Include(p => p.Fills)
                .Where(p => p.Status == "Active" && p.RefillsLeft > 0)
                .OrderBy(p => p.Id)
                .ToListAsync();

            return active
                .Where(p => p.Fills.Count > 0)
                .Select(p => new RefillRow(p.Id, p.PatientId, p.Drug, p.Fills.Max(f => f.FilledOn).AddDays(p.DaysSupply)))
                .Where(r => r.RunsOutOn >= today && r.RunsOutOn <= today.AddDays(7))
                .ToList();
            """,
            [
                new("First attempt: load only the last fill", """
                    // Do not load every fill, only the last one.
                    var active = await db.Prescriptions
                        .AsNoTracking()
                        .Where(p => p.Status == "Active" && p.RefillsLeft > 0)
                        .OrderBy(p => p.Id)
                        .ToListAsync();

                    var rows = new List<RefillRow>();
                    foreach (var p in active)
                    {
                        var last = await db.Fills
                            .Where(f => f.PrescriptionId == p.Id)
                            .OrderByDescending(f => f.FilledOn)
                            .FirstOrDefaultAsync();
                        if (last == null) continue;
                        var runsOut = last.FilledOn.AddDays(p.DaysSupply);
                        if (runsOut >= today && runsOut <= today.AddDays(7))
                            rows.Add(new RefillRow(p.Id, p.PatientId, p.Drug, runsOut));
                    }
                    return rows;
                    """),
                new("Second attempt: the database works out the last fill", """
                    var active = await db.Prescriptions
                        .AsNoTracking()
                        .Where(p => p.Status == "Active" && p.RefillsLeft > 0 && p.Fills.Any())
                        .OrderBy(p => p.Id)
                        .Select(p => new { p.Id, p.PatientId, p.Drug, p.DaysSupply, Last = p.Fills.Max(f => f.FilledOn) })
                        .ToListAsync();

                    return active
                        .Select(p => new RefillRow(p.Id, p.PatientId, p.Drug, p.Last.AddDays(p.DaysSupply)))
                        .Where(r => r.RunsOutOn >= today && r.RunsOutOn <= today.AddDays(7))
                        .ToList();
                    """),
            ], Prescriptions),

        new("visits", "Members without a visit in 90 days", "The care team invites these members to a check-in.",
            "VisitRow", "patient",
            """
            var members = await db.Patients
                .Include(p => p.Encounters)
                .Include(p => p.Membership)
                .OrderBy(p => p.Id)
                .ToListAsync();

            return members
                .Where(p => p.Membership.Status == "Active")
                .Where(p => p.Encounters.All(e => e.On < today.AddDays(-90)))
                .Select(p => new VisitRow(p.Id, p.Encounters.Count == 0 ? null : p.Encounters.Max(e => e.On)))
                .ToList();
            """,
            [
                new("First attempt: filter in the database", """
                    var since = today.AddDays(-90);
                    return await db.Patients
                        .AsNoTracking()
                        .Where(p => p.Membership.Status == "Active")
                        .Where(p => !p.Encounters.Any(e => e.On >= since))
                        .OrderBy(p => p.Id)
                        .Select(p => new VisitRow(p.Id, p.Encounters.Max(e => (DateOnly?)e.On)))
                        .ToListAsync();
                    """),
            ], People),
    ];

    public static CareTask Find(string? id) => All.FirstOrDefault(t => t.Id == id) ?? throw new NotAllowed($"There is no list called \"{id}\".");
}
