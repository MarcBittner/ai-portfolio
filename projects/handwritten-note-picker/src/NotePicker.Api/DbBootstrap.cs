using System.Reflection;
using System.Text.RegularExpressions;
using Microsoft.Data.SqlClient;

namespace NotePicker.Api;

public static partial class DbBootstrap
{
    public static async Task Apply(string connectionString)
    {
        await using var db = new SqlConnection(connectionString);
        await db.OpenAsync();
        var assembly = Assembly.GetExecutingAssembly();
        foreach (var name in assembly.GetManifestResourceNames().Where(n => n.EndsWith(".sql")).Order(StringComparer.Ordinal))
        {
            using var reader = new StreamReader(assembly.GetManifestResourceStream(name)!);
            foreach (var batch in Go().Split(await reader.ReadToEndAsync()).Where(b => !string.IsNullOrWhiteSpace(b)))
                await Run(db, batch);
        }
        foreach (var a in Seed.Accounts)
            await Run(db, """
                IF NOT EXISTS (SELECT 1 FROM dbo.Accounts WHERE Id = @Id)
                INSERT dbo.Accounts (Id, Company, FirstName, Role, Rep, AnnualValue, Play, Fact, DaysSinceTouch, DaysSinceLetter, OptedOut, AddressVerified, OpenComplaint)
                VALUES (@Id, @Company, @FirstName, @Role, @Rep, @AnnualValue, @Play, @Fact, @DaysSinceTouch, @DaysSinceLetter, @OptedOut, @AddressVerified, @OpenComplaint)
                """,
                ("@Id", a.Id), ("@Company", a.Company), ("@FirstName", a.FirstName), ("@Role", a.Role), ("@Rep", a.Rep),
                ("@AnnualValue", a.AnnualValue), ("@Play", a.Play), ("@Fact", a.Fact), ("@DaysSinceTouch", a.DaysSinceTouch),
                ("@DaysSinceLetter", a.DaysSinceLetter), ("@OptedOut", a.OptedOut), ("@AddressVerified", a.AddressVerified), ("@OpenComplaint", a.OpenComplaint));
        foreach (var (h, i) in Seed.History.Select((h, i) => (h, i)))
            await Run(db, """
                IF NOT EXISTS (SELECT 1 FROM dbo.PlayHistory WHERE Play = @Play)
                INSERT dbo.PlayHistory (Play, SortOrder, Mailed, MailedMeetings, Held, HeldMeetings)
                VALUES (@Play, @SortOrder, @Mailed, @MailedMeetings, @Held, @HeldMeetings)
                """,
                ("@Play", h.Play), ("@SortOrder", i), ("@Mailed", h.Mailed), ("@MailedMeetings", h.MailedMeetings), ("@Held", h.Held), ("@HeldMeetings", h.HeldMeetings));
    }

    private static async Task Run(SqlConnection db, string sql, params (string Name, object? Value)[] args)
    {
        await using var cmd = new SqlCommand(sql, db);
        foreach (var (name, value) in args) cmd.Parameters.AddWithValue(name, value ?? DBNull.Value);
        await cmd.ExecuteNonQueryAsync();
    }

    [GeneratedRegex(@"^\s*GO\s*$", RegexOptions.Multiline | RegexOptions.IgnoreCase)]
    private static partial Regex Go();
}
