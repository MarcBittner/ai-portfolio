using Microsoft.EntityFrameworkCore;

namespace ReleaseGate.Api;

public class ReviewRecord
{
    public int Id { get; set; }
    public string CaseTitle { get; set; } = "";
    public string Verdict { get; set; } = "";
    public string Failed { get; set; } = "";
    public string Unknown { get; set; } = "";
    public DateTime At { get; set; }
}

public class ReviewDb(DbContextOptions<ReviewDb> options) : DbContext(options)
{
    public DbSet<ReviewRecord> Reviews => Set<ReviewRecord>();
}

public static class Store
{
    public static async Task<bool> TrySave(ReviewDb db, string title, CheckResult res)
    {
        try
        {
            db.Reviews.Add(new ReviewRecord
            {
                CaseTitle = title, Verdict = res.Verdict,
                Failed = string.Join(",", res.Failed), Unknown = string.Join(",", res.Unknown), At = DateTime.UtcNow,
            });
            await db.SaveChangesAsync();
            return true;
        }
        catch (Exception e) when (e is DbUpdateException or InvalidOperationException)
        {
            return false;
        }
    }

    public static async Task<List<object>> Latest(ReviewDb db) =>
        (await db.Reviews.OrderByDescending(r => r.Id).Take(20).ToListAsync())
        .Select(r => (object)new { r.Id, case_title = r.CaseTitle, r.Verdict, failed = r.Failed, unknown = r.Unknown, at = r.At })
        .ToList();
}
