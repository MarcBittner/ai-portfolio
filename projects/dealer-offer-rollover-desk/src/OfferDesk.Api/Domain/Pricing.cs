using System.Globalization;

namespace OfferDesk.Domain;

/// <summary>Finds the lowest advertised number a vehicle may carry, and says why each program was or was not used.</summary>
public static class Pricing
{
    public const decimal DownPercent = 10m;
    public const decimal LeaseDown = 2999m;
    public const decimal AcquisitionFee = 695m;

    sealed record Pick(Incentive? Rate, IReadOnlyList<Incentive> Cash, int Amount)
    {
        public IEnumerable<Incentive> All => Rate is null ? Cash : Cash.Prepend(Rate);
        public decimal CashTotal => Cash.Sum(c => c.Value);
    }

    public static Evaluation Evaluate(Vehicle v, string region, Bulletin b, DateOnly day, bool explain = true)
    {
        var scoped = b.Programs.Select(p => (Program: p, Miss: WhyNot(p, v, region, day))).ToList();
        var proof = scoped.Where(x => x.Miss is null && x.Program.Condition != "").Select(x => x.Program).ToList();
        var traces = new List<DealTrace>();
        var terms = new Dictionary<DealType, string>();
        decimal largestCash = 0;

        foreach (var deal in Enum.GetValues<DealType>())
        {
            var adTerm = deal == DealType.Finance ? b.FinanceTerm : b.LeaseTerm;
            string? Misfit(Incentive p) =>
                !p.IsCash && p.Term != adTerm ? $"It is for {p.Term} months; the ads show {adTerm}." : null;

            var pool = scoped.Where(x => x.Miss is null && x.Program.Condition == "" && x.Program.AppliesTo(deal) && Misfit(x.Program) is null)
                .Select(x => x.Program).ToList();
            var best = Best(deal, v, b, pool, null);
            if (best is not null) largestCash = Math.Max(largestCash, best.CashTotal);
            var used = best?.All.ToList() ?? [];

            var notes = new List<ProgramNote>();
            foreach (var (p, miss) in scoped.Where(x => explain && x.Program.AppliesTo(deal)))
            {
                notes.Add(miss is not null ? new(p.Id, Describe(p), ProgramUse.DoesNotApply, miss)
                    : Misfit(p) is { } misfit ? new(p.Id, Describe(p), ProgramUse.DoesNotApply, misfit)
                    : p.Condition != "" ? new(p.Id, Describe(p), ProgramUse.NeedsProof, $"Only for {p.Condition}, so it goes in the fine print and never lowers the headline number.")
                    : used.Contains(p) ? new(p.Id, Describe(p), ProgramUse.Used, "Counted in this number.")
                    : new(p.Id, Describe(p), ProgramUse.Beaten, WhyBeaten(p, Best(deal, v, b, pool, p), best, used, deal)));
            }
            traces.Add(new(deal, best?.Amount, notes.OrderBy(n => n.Use).ToList(), best is null || !explain ? [] : Workings(deal, v, b, best)));
            terms[deal] = best is null ? "" : Terms(deal, v, b, best, proof.Where(p => p.AppliesTo(deal)));
        }

        int? Amount(DealType d) => traces.Single(t => t.Deal == d).Amount;
        return new(new(Amount(DealType.Price), Amount(DealType.Finance), Amount(DealType.Lease),
            terms[DealType.Price], terms[DealType.Finance], terms[DealType.Lease]), traces, largestCash);
    }

    static string? WhyNot(Incentive p, Vehicle v, string region, DateOnly day)
    {
        if (!p.Models.Contains(v.Model, StringComparer.OrdinalIgnoreCase)) return $"It is for {string.Join(", ", p.Models)}.";
        if (!p.Years.Contains(v.Year)) return $"It is for model year {string.Join(", ", p.Years)}.";
        if (!Covers(p.Trims, v.Trim)) return $"It does not cover the {v.Trim} trim.";
        if (!Covers(p.Regions, region)) return $"It does not run in the {region} region.";
        if (day < p.Starts) return $"It starts {Date(p.Starts)}.";
        if (day > p.Ends) return $"It ended {Date(p.Ends)}.";
        return null;
    }

    static bool Covers(IReadOnlyList<string> list, string value)
    {
        if (list.Contains("!" + value, StringComparer.OrdinalIgnoreCase)) return false;
        return list.Contains(value, StringComparer.OrdinalIgnoreCase) || list.Any(x => x.StartsWith('!') || x.Equals("all", StringComparison.OrdinalIgnoreCase));
    }

    static Pick? Best(DealType deal, Vehicle v, Bulletin b, IReadOnlyList<Incentive> pool, Incentive? must)
    {
        var rates = new List<Incentive?>();
        if (must is { IsCash: false }) rates.Add(must);
        else
        {
            if (deal != DealType.Lease) rates.Add(null);
            rates.AddRange(pool.Where(p => !p.IsCash));
        }
        Pick? best = null;
        foreach (var rate in rates)
        {
            if (rate is not null && must is not null && must != rate && rate.ConflictsWith(must)) continue;
            var cash = pool.Where(p => p.IsCash && p != must && !(rate?.ConflictsWith(p) ?? false) && !(must?.ConflictsWith(p) ?? false)).ToList();
            var chosen = MostCash(cash);
            if (must is { IsCash: true }) chosen.Add(must);
            chosen.Sort((x, y) => string.CompareOrdinal(x.Id, y.Id));
            var amount = Amount(deal, v, b, rate, chosen.Sum(c => c.Value));
            if (best is null || amount < best.Amount) best = new(rate, chosen, amount);
        }
        return best;
    }

    /// <summary>Programs nobody excludes are always taken; only the contested ones need a search.</summary>
    static List<Incentive> MostCash(List<Incentive> cash)
    {
        var contested = cash.Where(p => cash.Any(p.ConflictsWith)).OrderByDescending(p => p.Value).ThenBy(p => p.Id, StringComparer.Ordinal).ToList();
        var best = new List<Incentive>();
        decimal bestSum = 0;
        void Search(int i, List<Incentive> taken, decimal sum, decimal left)
        {
            if (sum > bestSum) { bestSum = sum; best = [.. taken]; }
            if (i == contested.Count || sum + left <= bestSum) return;
            var p = contested[i];
            if (!taken.Any(p.ConflictsWith))
            {
                taken.Add(p);
                Search(i + 1, taken, sum + p.Value, left - p.Value);
                taken.RemoveAt(taken.Count - 1);
            }
            Search(i + 1, taken, sum, left - p.Value);
        }
        Search(0, [], 0, contested.Sum(p => p.Value));
        return [.. cash.Except(contested), .. best];
    }

    static int Amount(DealType deal, Vehicle v, Bulletin b, Incentive? rate, decimal cash) => deal switch
    {
        DealType.Price => Whole(v.Price - cash),
        DealType.Finance => Finance(v.Price - cash, rate?.Value ?? b.StandardApr, b.FinanceTerm).Payment,
        _ => Lease(v, rate!, cash).Payment,
    };

    // Rounded up everywhere: an advertised payment may not be lower than the one in the contract.
    static int Whole(decimal amount) => (int)Math.Ceiling(amount);

    static (int Down, decimal Financed, int Payment) Finance(decimal price, decimal apr, int term)
    {
        var down = Whole(price * DownPercent / 100);
        var financed = price - down;
        if (apr == 0) return (down, financed, Whole(financed / term));
        var rate = apr / 1200m;
        var growth = 1m;
        for (var i = 0; i < term; i++) growth *= 1 + rate;
        return (down, financed, Whole(financed * rate * growth / (growth - 1)));
    }

    static (decimal Cap, decimal Residual, decimal Depreciation, decimal Rent, int Payment) Lease(Vehicle v, Incentive rate, decimal cash)
    {
        var cap = v.Price - cash + AcquisitionFee - LeaseDown;
        var residual = v.Msrp * rate.Residual / 100;
        var depreciation = (cap - residual) / rate.Term;
        var rent = (cap + residual) * rate.Value;
        return (cap, residual, depreciation, rent, Whole(depreciation + rent));
    }

    static string WhyBeaten(Incentive p, Pick? with, Pick? best, List<Incentive> used, DealType deal)
    {
        if (with is null || best is null) return "There is no lease program to combine it with.";
        var blockers = used.Where(p.ConflictsWith).Select(u => u.Id).ToList();
        if (blockers.Count == 0 && !p.IsCash) blockers.AddRange(used.Where(u => !u.IsCash).Select(u => u.Id));
        var why = blockers.Count == 0 ? "A better combination leaves it out." : $"Cannot run with {string.Join(", ", blockers)}.";
        var gap = with.Amount - best.Amount;
        return gap == 0 ? $"{why} Using it instead gives the same number."
            : $"{why} Using it instead gives {Money(with.Amount)}, which is {Money(gap)}{(deal == DealType.Price ? "" : " a month")} more.";
    }

    static List<MathLine> Workings(DealType deal, Vehicle v, Bulletin b, Pick pick)
    {
        var lines = new List<MathLine> { new("Dealer price", Money(v.Price)) };
        lines.AddRange(pick.Cash.Select(c => new MathLine($"{c.Id} factory cash", "-" + Money(c.Value))));
        var price = v.Price - pick.CashTotal;
        if (deal == DealType.Price) lines.Add(new("Advertised price", Money(pick.Amount)));
        if (deal == DealType.Finance)
        {
            var f = Finance(price, pick.Rate?.Value ?? b.StandardApr, b.FinanceTerm);
            lines.Add(new($"{DownPercent:0}% down", "-" + Money(f.Down)));
            lines.Add(new("Amount financed", Money(f.Financed)));
            lines.Add(new(pick.Rate is null ? "Standard rate" : $"{pick.Rate.Id} rate", $"{pick.Rate?.Value ?? b.StandardApr:0.##}% for {b.FinanceTerm} months"));
            lines.Add(new("Payment, rounded up", Money(f.Payment)));
        }
        if (deal == DealType.Lease)
        {
            var l = Lease(v, pick.Rate!, pick.CashTotal);
            lines.Add(new("Acquisition fee", Money(AcquisitionFee)));
            lines.Add(new("Customer down", "-" + Money(LeaseDown)));
            lines.Add(new("Adjusted cost", Money(l.Cap)));
            lines.Add(new($"Residual, {pick.Rate!.Residual:0.##}% of {Money(v.Msrp)} MSRP", Money(l.Residual)));
            lines.Add(new($"Depreciation over {pick.Rate.Term} months", Cents(l.Depreciation)));
            lines.Add(new($"Rent charge at {pick.Rate.Value.ToString("0.00000", CultureInfo.InvariantCulture)}", Cents(l.Rent)));
            lines.Add(new("Payment, rounded up", Money(l.Payment)));
        }
        return lines;
    }

    static string Terms(DealType deal, Vehicle v, Bulletin b, Pick pick, IEnumerable<Incentive> proof)
    {
        var parts = new List<string>();
        var cash = pick.CashTotal > 0 ? $" after {Money(pick.CashTotal)} factory cash" : "";
        if (deal == DealType.Price) parts.Add($"{Money(pick.Amount)}{cash}.");
        if (deal == DealType.Finance)
        {
            var f = Finance(v.Price - pick.CashTotal, pick.Rate?.Value ?? b.StandardApr, b.FinanceTerm);
            parts.Add($"{Money(f.Down)} down, {b.FinanceTerm} payments of {Money(f.Payment)} at {pick.Rate?.Value ?? b.StandardApr:0.##}% APR{cash}, on approved credit.");
        }
        if (deal == DealType.Lease)
            parts.Add($"{pick.Rate!.Term} payments of {Money(pick.Amount)}, {Money(pick.Amount + LeaseDown)} due at signing (first payment and {Money(LeaseDown)} down){cash}. No security deposit. 10,000 miles a year.");
        parts.Add($"Stock {v.Stock}. Tax, title, license and dealer fees extra.");
        var used = pick.All.ToList();
        if (used.Count > 0) parts.Add($"Programs {string.Join(", ", used.Select(p => p.Id))}. Ends {Date(used.Min(p => p.Ends))}.");
        parts.AddRange(proof.Select(p => $"{p.Condition[..1].ToUpperInvariant()}{p.Condition[1..]} may qualify for {Describe(p)}."));
        return string.Join(" ", parts);
    }

    public static string Describe(Incentive p) => p.Kind switch
    {
        ProgramKind.CustomerCash => $"{Money(p.Value)} customer cash",
        ProgramKind.FinanceCash => $"{Money(p.Value)} finance cash",
        ProgramKind.LeaseCash => $"{Money(p.Value)} lease cash",
        ProgramKind.SpecialApr => $"{p.Value:0.##}% APR for {p.Term} months",
        _ => $"lease rate {p.Value.ToString("0.00000", CultureInfo.InvariantCulture)}, {p.Residual:0.##}% residual, {p.Term} months",
    };

    public static string Money(decimal amount) => amount < 0
        ? "-" + Money(-amount)
        : "$" + amount.ToString(amount == decimal.Truncate(amount) ? "N0" : "N2", CultureInfo.InvariantCulture);
    static string Cents(decimal amount) => (amount < 0 ? "-$" : "$") + Math.Abs(amount).ToString("N2", CultureInfo.InvariantCulture);
    static string Date(DateOnly d) => d.ToString("MMMM d, yyyy", CultureInfo.InvariantCulture);
}
