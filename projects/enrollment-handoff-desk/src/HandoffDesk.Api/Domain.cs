namespace HandoffDesk.Api;

public sealed record Student(string Id, string Name, string Program);
public sealed record Failure(string StudentId, string Cause, int Attempts);
public sealed record Decision(string Option, string Reason);

public sealed record State(
    IReadOnlyList<Student> Students,
    IReadOnlySet<(string Student, int Step)> Done,
    IReadOnlyList<Failure> Failures,
    IReadOnlySet<string> Fixes,
    Decision? Decision);

public sealed record Cause(string Code, int Step, string Title, string Why, string? Fix, string Error);
public sealed record Option(string Code, string Title, string Effort, string Prevents, string Risk);

public static class Catalog
{
    public const string Term = "Spring B";
    public const int DaysToStart = 6;

    public static readonly string[] Steps =
    [
        "Admitted in CRM (Dynamics 365)",
        "Student record (Campus Nexus)",
        "Course registration",
        "Learning platform access",
    ];

    public static readonly Cause[] Causes =
    [
        new("mapping", 2, "New program code has no match",
            "The catalog added MED-CI-27. The mapping table that translates CRM program codes into student system codes was not updated, so the student record is rejected.",
            "Add mapping MED-CI-27 to CURR-INSTR",
            "422 program_code 'MED-CI-27' is not a known program"),
        new("duplicate", 2, "Applicant already has an alumni record",
            "A returning graduate applied with the same email. The student system refuses a second record for one email.",
            "Link to the existing alumni record",
            "409 email is already assigned to person record A-20931"),
        new("timeout", 4, "Learning platform did not answer",
            "The call timed out during a nightly restart of the learning platform. Nothing is wrong with the data, so a replay is enough.",
            null,
            "504 upstream timed out after 30 s"),
    ];

    public static readonly Option[] Options =
    [
        new("hand", "Add the missing mapping by hand each time", "Under 1 hour",
            "Nothing. The next new program code fails the same way.", "Low now, repeats every catalog change."),
        new("gate", "Block a catalog release until every program code has a mapping", "About 2 days",
            "The mapping failure, before any student is affected.", "A release can be held up by a missing row."),
        new("bus", "Move the integration onto an event bus", "About 6 weeks",
            "Lost messages on timeouts. Not the mapping failure.", "Large change close to a term start."),
    ];

    static readonly (string Name, string Program, string? Cause)[] Roster =
    [
        ("Alicia Moreno", "MED-CI-27", "mapping"), ("Devon Pratt", "MED-CI-27", "mapping"), ("Priya Raman", "MED-CI-27", "mapping"),
        ("Marcus Bell", "EDD-LEAD", "duplicate"), ("Hannah Osei", "MED-SPED", "timeout"), ("Luis Ortega", "MAT-SCI", "timeout"),
        ("Grace Lindqvist", "MED-SPED", null), ("Tom Reyes", "EDD-LEAD", null), ("Nadia Haddad", "MAT-SCI", null),
        ("Ben Carver", "MED-ADMIN", null), ("Mei Tanaka", "MED-ADMIN", null), ("Omar Diallo", "MED-SPED", null),
        ("Rosa Jimenez", "EDD-LEAD", null), ("Kyle Brandt", "MAT-SCI", null), ("Ifeoma Eze", "MED-ADMIN", null),
        ("Sam Whitfield", "MED-SPED", null), ("Julia Novak", "EDD-LEAD", null), ("Andre Fontaine", "MAT-SCI", null),
    ];

    public static (List<Student> Students, List<(string, int)> Done, List<Failure> Failures) Seed()
    {
        var students = new List<Student>();
        var done = new List<(string, int)>();
        var failures = new List<Failure>();
        for (var i = 0; i < Roster.Length; i++)
        {
            var (name, program, cause) = Roster[i];
            var id = $"APP-{1041 + i}";
            students.Add(new Student(id, name, program));
            var last = cause is null ? Steps.Length : Causes.First(c => c.Code == cause).Step - 1;
            for (var step = 1; step <= last; step++) done.Add((id, step));
            if (cause is not null) failures.Add(new Failure(id, cause, 1));
        }
        return (students, done, failures);
    }

    public static IEnumerable<(string Student, string Line)> SeedLog()
    {
        var (students, done, failures) = Seed();
        foreach (var s in students)
        {
            foreach (var (_, step) in done.Where(d => d.Item1 == s.Id)) yield return (s.Id, $"{Steps[step - 1]}: 200 ok");
            var f = failures.FirstOrDefault(x => x.StudentId == s.Id);
            if (f is null) continue;
            var c = Causes.First(x => x.Code == f.Cause);
            yield return (s.Id, $"{Steps[c.Step - 1]}: {c.Error}");
        }
    }
}
