using Microsoft.Data.Sqlite;
using Microsoft.EntityFrameworkCore;

namespace QueryReview.Clinic;

public class Patient
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public Membership? Membership { get; set; }
    public List<LabOrder> LabOrders { get; set; } = [];
    public List<Encounter> Encounters { get; set; } = [];
    public List<Prescription> Prescriptions { get; set; } = [];
}

public class Membership
{
    public int Id { get; set; }
    public int PatientId { get; set; }
    public string Status { get; set; } = "Active";
}

public class LabOrder
{
    public int Id { get; set; }
    public int PatientId { get; set; }
    public Patient Patient { get; set; } = null!;
    public string Panel { get; set; } = "";
    public string Status { get; set; } = "Ordered";
    public List<LabResult> Results { get; set; } = [];
}

public class LabResult
{
    public int Id { get; set; }
    public int LabOrderId { get; set; }
    public string Analyte { get; set; } = "";
    public double Value { get; set; }
    public double? Low { get; set; }
    public double? High { get; set; }
    public DateOnly ResultedOn { get; set; }
    public DateOnly? ReviewedOn { get; set; }
}

public class Encounter
{
    public int Id { get; set; }
    public int PatientId { get; set; }
    public string Kind { get; set; } = "Video";
    public DateOnly On { get; set; }
}

public class Prescription
{
    public int Id { get; set; }
    public int PatientId { get; set; }
    public Patient Patient { get; set; } = null!;
    public string Drug { get; set; } = "";
    public string Status { get; set; } = "Active";
    public int DaysSupply { get; set; }
    public int RefillsLeft { get; set; }
    public List<Fill> Fills { get; set; } = [];
}

public class Fill
{
    public int Id { get; set; }
    public int PrescriptionId { get; set; }
    public DateOnly FilledOn { get; set; }
}

public record ReviewRow(int LabOrderId, int PatientId, string Panel, DateOnly ResultedOn, bool OutOfRange);
public record RefillRow(int PrescriptionId, int PatientId, string Drug, DateOnly RunsOutOn);
public record VisitRow(int PatientId, DateOnly? LastVisit);

public class ClinicDb(DbContextOptions<ClinicDb> options) : DbContext(options)
{
    public DbSet<Patient> Patients => Set<Patient>();
    public DbSet<Membership> Memberships => Set<Membership>();
    public DbSet<LabOrder> LabOrders => Set<LabOrder>();
    public DbSet<LabResult> LabResults => Set<LabResult>();
    public DbSet<Encounter> Encounters => Set<Encounter>();
    public DbSet<Prescription> Prescriptions => Set<Prescription>();
    public DbSet<Fill> Fills => Set<Fill>();
}

/// <summary>An invented clinic, the same on every start. Read only once it is filled.</summary>
public static class Seed
{
    public const int People = 900;
    public static readonly DateOnly Today = new(2026, 3, 2);

    static readonly string[] First = ["Ada", "Ben", "Cleo", "Dov", "Esi", "Finn", "Gia", "Hugo", "Ines", "Jonas"];
    static readonly string[] Last = ["Alder", "Birch", "Cedar", "Dogwood", "Elm", "Fir", "Hazel", "Juniper", "Larch"];
    static readonly (string Panel, (string Name, double? Low, double? High, double Usual)[] Tests)[] Panels =
    [
        ("Metabolic", [("Glucose", 70, 99, 90), ("Creatinine", 0.6, 1.3, 1.0)]),
        ("Lipids", [("LDL", null, 130, 110), ("HDL", 40, null, 52)]),
        ("Thyroid", [("TSH", 0.4, 4.0, 2.1), ("Free T4", 0.8, 1.8, 1.2)]),
        ("Hormone", [("Testosterone", 264, 916, 480), ("Estradiol", null, 40, 24)]),
    ];

    public static List<Patient> Patients()
    {
        var r = new Random(236);
        int order = 0, result = 0, visit = 0, prescription = 0, fill = 0;
        var all = new List<Patient>();
        for (var id = 1; id <= People; id++)
        {
            var roll = r.NextDouble();
            var p = new Patient
            {
                Id = id,
                Name = $"{First[r.Next(First.Length)]} {Last[r.Next(Last.Length)]}",
                Membership = new() { Id = id, PatientId = id, Status = roll < 0.8 ? "Active" : roll < 0.92 ? "Paused" : "Ended" },
            };
            for (var n = r.Next(0, 3); n > 0; n--)
            {
                var (panel, tests) = Panels[r.Next(Panels.Length)];
                var status = r.NextDouble() switch { < 0.7 => "Resulted", < 0.85 => "Collected", < 0.95 => "Ordered", _ => "Cancelled" };
                var o = new LabOrder { Id = ++order, PatientId = id, Patient = p, Panel = panel, Status = status };
                if (status == "Resulted")
                {
                    var waiting = r.NextDouble() < 0.35;
                    var age = waiting ? (r.NextDouble() < 0.85 ? r.Next(0, 25) : r.Next(31, 70)) : r.Next(5, 300);
                    foreach (var (name, low, high, usual) in tests)
                        o.Results.Add(new()
                        {
                            Id = ++result, LabOrderId = o.Id, Analyte = name, Low = low, High = high,
                            Value = Math.Round(usual * (0.7 + 0.75 * r.NextDouble()), 1),
                            ResultedOn = Today.AddDays(-age), ReviewedOn = waiting ? null : Today.AddDays(-Math.Max(0, age - r.Next(0, 5))),
                        });
                }
                p.LabOrders.Add(o);
            }
            for (var n = r.Next(0, 4); n > 0; n--)
                p.Encounters.Add(new() { Id = ++visit, PatientId = id, Kind = r.Next(4) == 0 ? "Phone" : "Video", On = Today.AddDays(-r.Next(1, 240)) });
            for (var n = r.Next(0, 3); n > 0; n--)
            {
                var days = r.Next(3) == 0 ? 90 : 30;
                var rx = new Prescription
                {
                    Id = ++prescription, PatientId = id, Patient = p, DaysSupply = days, RefillsLeft = r.Next(0, 4),
                    Drug = new[] { "Levothyroxine", "Metformin", "Rosuvastatin", "Estradiol patch" }[r.Next(4)],
                    Status = r.Next(6) == 0 ? "Stopped" : "Active",
                };
                var on = Today.AddDays(-r.Next(0, days + 6));
                for (var f = r.Next(0, 5); f > 0; f--, on = on.AddDays(-days + r.Next(0, 4)))
                    rx.Fills.Add(new() { Id = ++fill, PrescriptionId = rx.Id, FilledOn = on });
                p.Prescriptions.Add(rx);
            }
            all.Add(p);
        }
        return all;
    }

    /// <summary>An in-memory database that holds these people and can no longer be written to.</summary>
    public static SqliteConnection Database(IEnumerable<Patient> people)
    {
        var link = new SqliteConnection("Data Source=:memory:");
        link.Open();
        using (var db = new ClinicDb(new DbContextOptionsBuilder<ClinicDb>().UseSqlite(link).Options))
        {
            db.Database.EnsureCreated();
            db.ChangeTracker.AutoDetectChangesEnabled = false;
            db.Patients.AddRange(people);
            db.SaveChanges();
        }
        using var lockIt = link.CreateCommand();
        lockIt.CommandText = "ANALYZE; PRAGMA query_only = 1;";
        lockIt.ExecuteNonQuery();
        return link;
    }
}
