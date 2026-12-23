using System.Globalization;

namespace FundAllocation;

public static class Engine
{
    public static Allocation Calculate(FundData fund, CapitalCall call, Rules rules)
    {
        var days = call.To.DayNumber - call.From.DayNumber + 1;
        var yearPart = rules.ActualDays ? days / 365m : 0.25m;
        var yearText = rules.ActualDays ? $"{days}/365 days" : "1/4 year";

        var fees = fund.Investors.Select(i => i.Commitment * i.FeeRate * yearPart).ToArray();
        var fee = Round(fees, rules.ExactPennies);

        var inDeal = fund.Investors.Where(i => !call.Excused.Contains(i.Id)).ToArray();
        var dealBase = rules.ReallocateExcused ? inDeal.Sum(i => i.Commitment) : fund.Investors.Sum(i => i.Commitment);
        var allBase = fund.Investors.Sum(i => i.Commitment);

        var deals = fund.Investors
            .Select(i => call.Excused.Contains(i.Id) ? 0m : call.Investment * i.Commitment / dealBase).ToArray();
        var deal = Round(deals, rules.ExactPennies);
        var costs = fund.Investors.Select(i => call.Expenses * i.Commitment / allBase).ToArray();
        var cost = Round(costs, rules.ExactPennies);

        var lines = fund.Investors.Select((i, n) => new Line(
            i.Id,
            new(fee.Amounts[n], $"{Money(i.Commitment)} commitment x {Percent(i.FeeRate)} fee x {yearText}", fees[n], fee.Adjustments[n]),
            new(deal.Amounts[n], call.Excused.Contains(i.Id)
                ? $"Excused from {call.Deal}: pays nothing"
                : $"{Money(call.Investment)} for {call.Deal} x {Money(i.Commitment)} / {Money(dealBase)}", deals[n], deal.Adjustments[n]),
            new(cost.Amounts[n], $"{Money(call.Expenses)} expenses x {Money(i.Commitment)} / {Money(allBase)}", costs[n], cost.Adjustments[n])
        )).ToArray();

        // The fee due is what the agreements say (actual days once adopted); investment and expenses are fixed totals.
        var expected = Cents(fees.Sum()) + call.Investment + call.Expenses;
        return new(call.Id, lines, expected, lines.Sum(l => l.Total));
    }

    /// Largest remainder: round every share down, then give the leftover pennies to the largest remainders.
    public static (decimal[] Amounts, decimal[] Adjustments) Round(decimal[] shares, bool exact)
    {
        var naive = shares.Select(Cents).ToArray();
        if (!exact) return (naive, shares.Select(_ => 0m).ToArray());

        var amounts = shares.Select(s => Math.Floor(s * 100m) / 100m).ToArray();
        var leftover = (int)((Cents(shares.Sum()) - amounts.Sum()) * 100m);
        foreach (var n in Enumerable.Range(0, shares.Length)
                     .OrderByDescending(n => shares[n] - amounts[n]).ThenBy(n => n).Take(leftover))
            amounts[n] += 0.01m;
        return (amounts, amounts.Select((a, n) => a - naive[n]).ToArray());
    }

    public static decimal Cents(decimal value) => Math.Round(value, 2, MidpointRounding.AwayFromZero);

    static string Money(decimal v) => v.ToString("$#,##0.##", CultureInfo.InvariantCulture);
    static string Percent(decimal v) => (v * 100m).ToString("0.##", CultureInfo.InvariantCulture) + "%";
}
