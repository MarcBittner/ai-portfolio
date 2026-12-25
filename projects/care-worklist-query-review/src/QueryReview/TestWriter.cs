using System.Globalization;
using System.Text;
using QueryReview.Clinic;

namespace QueryReview;

/// <summary>Writes the kept tests as an xUnit file. Each test makes its own small database.</summary>
public static class TestWriter
{
    public static string Write(CareTask task, IEnumerable<Kept> kept, Reviewer reviewer)
    {
        var t = new StringBuilder($$"""
            using Microsoft.Data.Sqlite;
            using Microsoft.EntityFrameworkCore;
            using QueryReview.Clinic;
            using Xunit;

            // {{task.Title}}. Queries.Run is the method under test: put your own class here.
            public class {{char.ToUpperInvariant(task.Id[0]) + task.Id[1..]}}ListTests
            {
                static readonly DateOnly Today = {{Day(Seed.Today)}};

                static async Task<List<{{task.Row}}>> ListFor(Patient patient)
                {
                    await using var link = new SqliteConnection("Data Source=:memory:");
                    await link.OpenAsync();
                    await using var db = new ClinicDb(new DbContextOptionsBuilder<ClinicDb>().UseSqlite(link).Options);
                    await db.Database.EnsureCreatedAsync();
                    db.Patients.Add(patient);
                    await db.SaveChangesAsync();
                    db.ChangeTracker.Clear();
                    return await Queries.Run(db, Today);
                }

            """);
        var key = task.Row switch { "ReviewRow" => "LabOrderId", "RefillRow" => "PrescriptionId", _ => "PatientId" };
        foreach (var k in kept)
        {
            t.Append($$"""

                    // {{k.Fact}}
                    [Fact]
                    public async Task {{Title(task.Thing)}}_{{k.Key}}_is_{{(k.Listed ? "listed" : "not_listed")}}()
                    {
                        var rows = await ListFor(new Patient
                        {
                {{Body(reviewer.Alone(task, k.Key))}}
                        });
                        Assert.{{(k.Listed ? "Contains" : "DoesNotContain")}}(rows, r => r.{{key}} == {{k.Key}});
                    }

                """);
        }
        return t.Append("}\n").ToString();
    }

    static string Title(string s) => char.ToUpperInvariant(s[0]) + s[1..].Replace(' ', '_');
    static string Day(DateOnly d) => $"new DateOnly({d.Year}, {d.Month}, {d.Day})";
    static string Num(double? v) => v is null ? "null" : v.Value.ToString(CultureInfo.InvariantCulture);

    static string Body(Patient p)
    {
        const string pad = "            ";
        var lines = new List<string> { $"Id = {p.Id}, Name = \"Test Patient\",", $"Membership = new() {{ PatientId = {p.Id}, Status = \"{p.Membership!.Status}\" }}," };
        foreach (var o in p.LabOrders)
        {
            lines.Add($"LabOrders = [new() {{ Id = {o.Id}, Panel = \"{o.Panel}\", Status = \"{o.Status}\", Results =");
            lines.Add("[");
            lines.AddRange(o.Results.Select(r => $"    new() {{ Analyte = \"{r.Analyte}\", Value = {Num(r.Value)}, Low = {Num(r.Low)}, High = {Num(r.High)}, ResultedOn = {Day(r.ResultedOn)}{(r.ReviewedOn is { } d ? $", ReviewedOn = {Day(d)}" : "")} }},"));
            lines.Add("] }],");
        }
        foreach (var x in p.Prescriptions)
        {
            lines.Add($"Prescriptions = [new() {{ Id = {x.Id}, Drug = \"{x.Drug}\", Status = \"{x.Status}\", DaysSupply = {x.DaysSupply}, RefillsLeft = {x.RefillsLeft}, Fills =");
            lines.Add($"    [{string.Join(", ", x.Fills.Select(f => $"new() {{ FilledOn = {Day(f.FilledOn)} }}"))}] }}],");
        }
        if (p.Encounters.Count > 0) lines.Add($"Encounters = [{string.Join(", ", p.Encounters.Select(e => $"new() {{ Kind = \"{e.Kind}\", On = {Day(e.On)} }}"))}],");
        return string.Join('\n', lines.Select(l => pad + l));
    }
}
