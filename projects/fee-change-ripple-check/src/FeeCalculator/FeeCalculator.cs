using FeeChange.Contracts;
using Npgsql;

namespace FeeChange.FeeCalculator;

public sealed record Person(DateOnly Born, bool Student);

public sealed record Charge(string ReasonCode, int AmountCents);

public sealed class Calculator : IBankProgram
{
    public const int MinimumBalanceCents = 150_000;

    private const string HolderRead = "SELECT account_no, balance_cents, born, is_student FROM account_fee_v";
    private const string FeeRead = "SELECT fee_cents FROM fee_schedule";

    public string Key => "calculator";
    public string Name => "Fee calculator";
    public string Job => "Decides the monthly fee, or why it is waived";
    public IReadOnlyList<string> Reads(Release release) => [HolderRead, FeeRead];

    /// <summary>A leap-day birthday counts on 1 March in other years.</summary>
    public static int Age(DateOnly born, DateOnly on) =>
        on.Year - born.Year - ((on.Month, on.Day).CompareTo((born.Month, born.Day)) < 0 ? 1 : 0);

    public static Charge Decide(FeeRule rule, int balanceCents, IReadOnlyList<Person> holders, DateOnly feeDate, int feeCents)
    {
        if (balanceCents >= MinimumBalanceCents) return new("MINB", 0);
        if (holders.Any(h => Age(h.Born, feeDate) <= rule.YouthAge)) return new("YTH", 0);
        if (rule.StudentAge is { } limit && holders.Any(h => h.Student && Young(Age(h.Born, feeDate), limit, rule)))
            return new(rule.StudentCode, 0);
        return new("FEE", feeCents);
    }

    private static bool Young(int age, int limit, FeeRule rule) => rule.StudentAgeIncluded ? age <= limit : age < limit;

    public static async Task<Charge> Run(NpgsqlConnection db, FeeRule rule, string number, DateOnly feeDate)
    {
        var rows = await db.Query($"{HolderRead} WHERE account_no = $1",
            r => (Balance: r.GetInt32(1), Holder: new Person(r.GetFieldValue<DateOnly>(2), r.GetBoolean(3))), number);
        var fee = (await db.Query(FeeRead, r => r.GetInt32(0))).Single();
        var charge = Decide(rule, rows[0].Balance, rows.Select(r => r.Holder).ToList(), feeDate, fee);
        await db.Run("INSERT INTO fee_charge VALUES ($1, $2, $3, $4)", number, feeDate, charge.ReasonCode, charge.AmountCents);
        return charge;
    }
}
