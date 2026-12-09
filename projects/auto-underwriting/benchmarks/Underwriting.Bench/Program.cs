using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Running;
using Underwriting.Contracts;

BenchmarkSwitcher.FromAssembly(typeof(Bench).Assembly).Run(args);

[MemoryDiagnoser]
public class Bench
{
    static readonly RuleInputs Clean = new(1_800_000, 60, 2_200_000, 700_000,
        CreditScore: 765, TradelineCount: 9, DerogatoryCount: 0, BankruptcyCount: 0, MonthlyDebtCents: 90_000,
        VerifiedMonthlyIncomeCents: 700_000, EmploymentMonths: 48, Identity: IdentityMatch.Match, FraudAlertCount: 0);
    static readonly RuleInputs HighDebt = Clean with { MonthlyDebtCents = 320_000 };

    readonly RuleSet rules = RuleSet.InEffect(SeedRuleSets.All, new DateTimeOffset(2026, 12, 9, 0, 0, 0, TimeSpan.Zero));
    DecisionResult result = null!;

    [GlobalSetup]
    public void Setup() => result = RulesEngine.Evaluate(rules, Clean, []);

    [Benchmark] public DecisionResult Evaluate_Approve() => RulesEngine.Evaluate(rules, Clean, []);

    [Benchmark] public DecisionResult Evaluate_Decline() => RulesEngine.Evaluate(rules, HighDebt, []);

    [Benchmark] public string Fingerprint() => RulesEngine.Fingerprint(result);
}
