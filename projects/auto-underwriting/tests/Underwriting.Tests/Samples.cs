namespace Underwriting.Tests;

public static class Samples
{
    public static readonly DateTimeOffset Now = new(2026, 12, 9, 12, 0, 0, TimeSpan.Zero);

    public static RuleSet Rules => RuleSet.InEffect(SeedRuleSets.All, Now);

    public static readonly LoanRequest Loan = new(1_800_000, 60, 2_200_000, 700_000);

    public static readonly RuleInputs Clean = new(1_800_000, 60, 2_200_000, 700_000,
        CreditScore: 765, TradelineCount: 9, DerogatoryCount: 0, BankruptcyCount: 0, MonthlyDebtCents: 90_000,
        VerifiedMonthlyIncomeCents: 700_000, EmploymentMonths: 48, Identity: IdentityMatch.Match, FraudAlertCount: 0);

    public static DecisionResult Evaluate(RuleInputs inputs, params string[] unavailable) => RulesEngine.Evaluate(Rules, inputs, unavailable);
}
