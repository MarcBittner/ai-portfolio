using System.Security.Cryptography;
using System.Text;

namespace NotePicker.Api;

public record Pick(
    int Id, string Company, string FirstName, string Role, string Rep, decimal AnnualValue,
    string Play, string PlayName, string Fact, double Lift, decimal ExpectedAdded);

public record Skipped(int Id, string Company, string Reason);

public record WeekPlan(IReadOnlyList<Pick> Send, IReadOnlyList<Pick> HoldBack, IReadOnlyList<Skipped> Blocked, int Waiting);

public static class Week
{
    public const int HoldOutPercent = 20;

    /// <summary>Stable per account and week, so nobody can move an account out of the control group by reloading.</summary>
    public static bool HeldOut(int accountId, string week)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes($"{week}:{accountId}"));
        return BitConverter.ToUInt32(hash, 0) % 100 < HoldOutPercent;
    }

    public static WeekPlan Plan(IReadOnlyList<Ranked> ranked, IReadOnlyList<Blocked> blocked, int capacity, string week, IReadOnlySet<int> passed)
    {
        var send = new List<Pick>();
        var hold = new List<Pick>();
        var waiting = 0;
        foreach (var r in ranked)
        {
            if (passed.Contains(r.Account.Id)) continue;
            if (send.Count >= capacity) { waiting++; continue; }
            (HeldOut(r.Account.Id, week) ? hold : send).Add(ToPick(r));
        }
        var skipped = blocked.Select(b => new Skipped(b.Account.Id, b.Account.Company, b.Reason)).ToList();
        skipped.AddRange(ranked.Where(r => passed.Contains(r.Account.Id))
            .Select(r => new Skipped(r.Account.Id, r.Account.Company, "Rep passed this week")));
        return new WeekPlan(send, hold, skipped, waiting);
    }

    private static Pick ToPick(Ranked r)
    {
        var a = r.Account;
        return new Pick(a.Id, a.Company, a.FirstName, a.Role, a.Rep, a.AnnualValue, a.Play, Plays.Names[a.Play], a.Fact, r.Lift, r.ExpectedAdded);
    }
}
