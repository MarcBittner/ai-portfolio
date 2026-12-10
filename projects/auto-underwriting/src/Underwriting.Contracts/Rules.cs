using System;
using System.Collections.Generic;
using System.Linq;

namespace Underwriting.Contracts
{
    public enum Metric
    {
        CreditScore, TradelineCount, DerogatoryCount, BankruptcyCount, DebtToIncome, PaymentToIncome, LoanToValue,
        EmploymentMonths, IncomeVariance, IdentityScore, FraudAlertCount, LoanAmountCents, TermMonths
    }

    public enum Direction { AtLeast, AtMost }

    /// <summary>
    /// One rule, stored as data. For <see cref="Direction.AtLeast"/> a value below a bound trips it; for
    /// <see cref="Direction.AtMost"/> a value above it does. A value equal to a bound passes. Rank orders adverse-action
    /// reasons: 1 has the most impact.
    /// </summary>
    public sealed record RuleDefinition(
        string Id,
        string Name,
        Metric Metric,
        Direction Direction,
        decimal? DeclineBound,
        decimal? ReferBound,
        decimal? ConditionBound,
        string? Condition,
        string ReasonCode,
        int Rank);

    public sealed record RiskTier(string Name, int MinScore, int AprMinBps, int AprMaxBps);

    public sealed record RuleSet(int Version, DateTimeOffset EffectiveFrom, IReadOnlyList<RuleDefinition> Rules, IReadOnlyList<RiskTier> Tiers)
    {
        /// <summary>Rules are data, so a bad row must stop decisions rather than skew them.</summary>
        public void Validate()
        {
            Require(Rules.Count > 0 && Tiers.Count > 0, "needs at least one rule and one risk tier");
            Require(Rules.Select(r => r.Id).Distinct(StringComparer.Ordinal).Count() == Rules.Count, "has two rules with one id");
            Require(Rules.Select(r => r.Rank).Distinct().Count() == Rules.Count, "has two rules with one rank");
            foreach (var r in Rules)
            {
                Require(ReasonCodes.All.ContainsKey(r.ReasonCode), "has an unknown reason code on rule " + r.Id);
                Require(r.DeclineBound != null || r.ReferBound != null || r.ConditionBound != null, "has no bound on rule " + r.Id);
                Require((r.ConditionBound == null) == (r.Condition == null), "has a condition bound without its text, or the reverse, on rule " + r.Id);
                Require(Ordered(r.Direction, r.DeclineBound, r.ReferBound) && Ordered(r.Direction, r.ReferBound, r.ConditionBound)
                    && Ordered(r.Direction, r.DeclineBound, r.ConditionBound), "has bounds out of order on rule " + r.Id);
            }
            Require(Tiers.Select(t => t.MinScore).Distinct().Count() == Tiers.Count, "has two tiers with one minimum score");
            Require(Tiers.All(t => t.AprMinBps >= 0 && t.AprMinBps <= t.AprMaxBps && t.AprMaxBps <= 10_000), "has a tier with an impossible rate band");
        }

        void Require(bool ok, string problem)
        {
            if (!ok) throw new InvalidOperationException($"Rule set v{Version} {problem}");
        }

        // The harsher bound lies further from passing values: lower for a minimum, higher for a maximum.
        static bool Ordered(Direction d, decimal? harsher, decimal? milder) =>
            harsher == null || milder == null || (d == Direction.AtLeast ? harsher <= milder : harsher >= milder);

        /// <summary>The newest version already in effect at <paramref name="at"/>.</summary>
        public static RuleSet InEffect(IEnumerable<RuleSet> sets, DateTimeOffset at) =>
            sets.Where(s => s.EffectiveFrom <= at).OrderByDescending(s => s.EffectiveFrom).ThenByDescending(s => s.Version).FirstOrDefault()
            ?? throw new InvalidOperationException("No rule set is in effect");
    }

    /// <summary>Principal reasons for adverse action, worded after Regulation B, 12 CFR 1002, Appendix C.</summary>
    public static class ReasonCodes
    {
        public static readonly IReadOnlyDictionary<string, string> All = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            ["CREDIT_SCORE"] = "Credit score below our minimum",
            ["BANKRUPTCY"] = "Bankruptcy",
            ["DELINQUENCY"] = "Delinquent past or present credit obligations",
            ["DEBT_TO_INCOME"] = "Income insufficient for amount of credit requested and existing obligations",
            ["PAYMENT_TO_INCOME"] = "Income insufficient for amount of credit requested",
            ["COLLATERAL"] = "Value of collateral not sufficient",
            ["EMPLOYMENT"] = "Length of employment",
            ["THIN_FILE"] = "Limited credit experience",
            ["LOAN_AMOUNT"] = "Amount requested is outside our lending limits",
            ["LOAN_TERM"] = "Term requested is outside our lending limits",
            ["INCOME_UNVERIFIED"] = "Unable to verify income",
            ["IDENTITY_UNVERIFIED"] = "Unable to verify identity",
            ["APPLICATION_UNVERIFIED"] = "Unable to verify application information",
        };

        public const int MaxPerNotice = 4;
    }

    /// <summary>The rule sets a new database is seeded with.</summary>
    public static class SeedRuleSets
    {
        const string PayStubs = "Verify income with the two most recent pay stubs";
        const string Gap = "Require guaranteed asset protection (GAP) coverage";

        public static IReadOnlyList<RuleSet> All { get; } = new[]
        {
            Build(1, new DateTimeOffset(2026, 1, 1, 0, 0, 0, TimeSpan.Zero), dtiDecline: 0.45m, dtiRefer: 0.40m),
            Build(2, new DateTimeOffset(2026, 11, 1, 0, 0, 0, TimeSpan.Zero), dtiDecline: 0.43m, dtiRefer: 0.38m),
        };

        static RuleSet Build(int version, DateTimeOffset from, decimal dtiDecline, decimal dtiRefer) => new RuleSet(version, from, new[]
        {
            Min("CREDIT_SCORE", "Credit score", Metric.CreditScore, 580, 640, "CREDIT_SCORE", 1),
            Max("BANKRUPTCY", "Bankruptcies in 7 years", Metric.BankruptcyCount, 0, null, "BANKRUPTCY", 2),
            Max("DEROGATORIES", "Derogatory marks in 24 months", Metric.DerogatoryCount, 3, 1, "DELINQUENCY", 3),
            new RuleDefinition("DTI", "Debt-to-income", Metric.DebtToIncome, Direction.AtMost, dtiDecline, dtiRefer, 0.33m, PayStubs, "DEBT_TO_INCOME", 4),
            Max("PTI", "Payment-to-income", Metric.PaymentToIncome, 0.20m, 0.15m, "PAYMENT_TO_INCOME", 5),
            new RuleDefinition("LTV", "Loan-to-value", Metric.LoanToValue, Direction.AtMost, 1.25m, 1.10m, 0.90m, Gap, "COLLATERAL", 6),
            Min("EMPLOYMENT", "Months with current employer", Metric.EmploymentMonths, 3, 12, "EMPLOYMENT", 7),
            Min("CREDIT_HISTORY", "Open and closed credit accounts", Metric.TradelineCount, null, 2, "THIN_FILE", 8),
            Max("MAX_AMOUNT", "Largest loan (cents)", Metric.LoanAmountCents, 7_500_000, null, "LOAN_AMOUNT", 9),
            Min("MIN_AMOUNT", "Smallest loan (cents)", Metric.LoanAmountCents, 100_000, null, "LOAN_AMOUNT", 10),
            Max("MAX_TERM", "Longest term (months)", Metric.TermMonths, 84, null, "LOAN_TERM", 11),
            Max("INCOME_MATCH", "Gap between stated and verified income", Metric.IncomeVariance, null, 0.20m, "INCOME_UNVERIFIED", 12),
            // Identity and fraud signals always go to a person: they are never an automatic decline.
            Min("IDENTITY", "Identity match (2 = full)", Metric.IdentityScore, null, 2, "IDENTITY_UNVERIFIED", 13),
            Max("FRAUD", "Fraud alerts", Metric.FraudAlertCount, null, 0, "APPLICATION_UNVERIFIED", 14),
        }, new[]
        {
            new RiskTier("A", 740, 699, 899),
            new RiskTier("B", 680, 999, 1299),
            new RiskTier("C", 640, 1399, 1799),
            new RiskTier("D", 580, 1899, 2399),
        });

        static RuleDefinition Min(string id, string name, Metric m, decimal? decline, decimal? refer, string reason, int rank) =>
            new RuleDefinition(id, name, m, Direction.AtLeast, decline, refer, null, null, reason, rank);

        static RuleDefinition Max(string id, string name, Metric m, decimal? decline, decimal? refer, string reason, int rank) =>
            new RuleDefinition(id, name, m, Direction.AtMost, decline, refer, null, null, reason, rank);
    }
}
