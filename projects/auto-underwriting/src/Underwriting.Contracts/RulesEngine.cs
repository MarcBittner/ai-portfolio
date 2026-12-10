using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;

namespace Underwriting.Contracts
{
    /// <summary>Pure: the same rule set, inputs and unavailable sources always give the same result.</summary>
    public static class RulesEngine
    {
        public static DecisionResult Evaluate(RuleSet ruleSet, RuleInputs inputs, IReadOnlyList<string> unavailableSources)
        {
            ruleSet.Validate();

            var tier = inputs.CreditScore is int score
                ? ruleSet.Tiers.Where(t => score >= t.MinScore).OrderByDescending(t => t.MinScore).FirstOrDefault()
                : null;
            // Without a tier the payment is estimated at the highest rate on the sheet.
            var payment = Calculations.MonthlyPaymentCents(inputs.LoanAmountCents, tier?.AprMaxBps ?? ruleSet.Tiers.Max(t => t.AprMaxBps), inputs.TermMonths);

            var outcomes = new List<RuleOutcome>(ruleSet.Rules.Count);
            var conditions = new List<string>();
            foreach (var rule in ruleSet.Rules.OrderBy(r => r.Rank).ThenBy(r => r.Id, StringComparer.Ordinal))
            {
                var value = Observe(rule.Metric, inputs, payment);
                var verdict = Judge(rule, value, out var limit);
                outcomes.Add(new RuleOutcome(rule.Id, rule.Name, verdict, value, limit, verdict == Verdict.Pass ? null : rule.ReasonCode));
                if (verdict == Verdict.Pass && value is decimal v && rule.ConditionBound is decimal bound && Beyond(rule.Direction, v, bound) && rule.Condition != null)
                    conditions.Add(rule.Condition);
            }

            var failed = outcomes.Where(o => o.Verdict == Verdict.Fail).ToList();
            var referred = outcomes.Where(o => o.Verdict == Verdict.Refer).ToList();

            // If identity is in doubt the bureau and income data may be someone else's, so they cannot support a decline.
            var doubted = referred.Concat(failed).ToList();
            var identityInDoubt = Includes(ruleSet, doubted, Metric.IdentityScore, Metric.FraudAlertCount);
            // Likewise a ratio over income that the applicant and the verifier disagree about.
            var disputedIncomeDecides = Includes(ruleSet, doubted, Metric.IncomeVariance) && Includes(ruleSet, failed, Metric.DebtToIncome, Metric.PaymentToIncome);

            Outcome outcome;
            // Missing data is never decided automatically, in either direction.
            if (unavailableSources.Count > 0 || identityInDoubt || disputedIncomeDecides) outcome = Outcome.Refer;
            else if (failed.Count > 0) outcome = Outcome.Decline;
            else if (referred.Count > 0 || tier == null) outcome = Outcome.Refer;
            else outcome = conditions.Count > 0 ? Outcome.ApproveWithConditions : Outcome.Approve;

            var approved = outcome == Outcome.Approve || outcome == Outcome.ApproveWithConditions;
            var reasons = outcome == Outcome.Decline
                ? failed.Select(o => o.ReasonCode!).Distinct().Take(ReasonCodes.MaxPerNotice).ToList()
                : new List<string>();

            return new DecisionResult(
                outcome,
                tier?.Name,
                approved ? tier!.AprMinBps : (int?)null,
                approved ? tier!.AprMaxBps : (int?)null,
                payment,
                outcomes,
                reasons,
                approved ? conditions : new List<string>(),
                outcome == Outcome.Refer ? Classify(ruleSet, doubted, unavailableSources) : (ExceptionKind?)null,
                unavailableSources.OrderBy(s => s, StringComparer.Ordinal).ToList());
        }

        /// <summary>A canonical rendering of a result, for comparing a replay with the record.</summary>
        public static string Fingerprint(DecisionResult r)
        {
            var b = new StringBuilder();
            b.Append(r.Outcome).Append('|').Append(r.RiskTier).Append('|').Append(r.AprMinBps).Append('|').Append(r.AprMaxBps).Append('|')
             .Append(r.MonthlyPaymentCents).Append('|').Append(r.Exception).Append('|')
             .Append(string.Join(",", r.AdverseActionReasons)).Append('|').Append(string.Join(",", r.Conditions)).Append('|')
             .Append(string.Join(",", r.UnavailableSources));
            foreach (var o in r.Rules)
                b.Append('|').Append(o.RuleId).Append(':').Append(o.Verdict).Append(':').Append(Number(o.Observed)).Append(':').Append(Number(o.Limit)).Append(':').Append(o.ReasonCode);
            return b.ToString();
        }

        static string Number(decimal? d) => d?.ToString("0.####", CultureInfo.InvariantCulture) ?? "-";

        static decimal? Observe(Metric metric, RuleInputs i, long payment) => metric switch
        {
            Metric.CreditScore => i.CreditScore,
            Metric.TradelineCount => i.TradelineCount,
            Metric.DerogatoryCount => i.DerogatoryCount,
            Metric.BankruptcyCount => i.BankruptcyCount,
            Metric.DebtToIncome => i.MonthlyDebtCents is long debt && i.VerifiedMonthlyIncomeCents is long income ? Calculations.Ratio(debt + payment, income) : null,
            Metric.PaymentToIncome => i.VerifiedMonthlyIncomeCents is long verified ? Calculations.Ratio(payment, verified) : null,
            Metric.LoanToValue => Calculations.Ratio(i.LoanAmountCents, i.CollateralValueCents),
            Metric.EmploymentMonths => i.EmploymentMonths,
            Metric.IncomeVariance => i.VerifiedMonthlyIncomeCents is long v ? Calculations.Ratio(Math.Abs(i.StatedMonthlyIncomeCents - v), i.StatedMonthlyIncomeCents) : null,
            Metric.IdentityScore => i.Identity is IdentityMatch m ? (int)m : (decimal?)null,
            Metric.FraudAlertCount => i.FraudAlertCount,
            Metric.LoanAmountCents => i.LoanAmountCents,
            Metric.TermMonths => i.TermMonths,
            _ => throw new InvalidOperationException("Unknown metric " + metric),
        };

        static Verdict Judge(RuleDefinition rule, decimal? value, out decimal? limit)
        {
            if (value is not decimal v)
            {
                limit = null;
                return Verdict.Refer;
            }
            if (rule.DeclineBound is decimal decline && Beyond(rule.Direction, v, decline))
            {
                limit = decline;
                return Verdict.Fail;
            }
            if (rule.ReferBound is decimal refer && Beyond(rule.Direction, v, refer))
            {
                limit = refer;
                return Verdict.Refer;
            }
            limit = rule.ReferBound ?? rule.DeclineBound;
            return Verdict.Pass;
        }

        static bool Beyond(Direction direction, decimal value, decimal bound) =>
            direction == Direction.AtLeast ? value < bound : value > bound;

        static bool Includes(RuleSet ruleSet, List<RuleOutcome> outcomes, params Metric[] metrics) =>
            outcomes.Any(o => ruleSet.Rules.Any(r => r.Id == o.RuleId && metrics.Contains(r.Metric)));

        static ExceptionKind Classify(RuleSet ruleSet, List<RuleOutcome> doubted, IReadOnlyList<string> unavailableSources)
        {
            if (unavailableSources.Count > 0) return ExceptionKind.PullFailure;
            return Includes(ruleSet, doubted, Metric.IncomeVariance, Metric.IdentityScore, Metric.FraudAlertCount)
                ? ExceptionKind.DataConflict
                : ExceptionKind.PolicyReferral;
        }
    }
}
