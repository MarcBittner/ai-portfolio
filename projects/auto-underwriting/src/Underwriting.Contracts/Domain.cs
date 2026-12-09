using System;
using System.Collections.Generic;

namespace Underwriting.Contracts
{
    public enum IdentityMatch { Mismatch = 0, Partial = 1, Match = 2 }
    public enum Verdict { Pass, Refer, Fail }
    public enum Outcome { Approve, ApproveWithConditions, Decline, Refer }
    public enum ExceptionKind { PullFailure, DataConflict, PolicyReferral, DeclineOverride }
    public enum PullStatus { Ok, Failed, TimedOut, CircuitOpen }

    public sealed record LoanRequest(long LoanAmountCents, int TermMonths, long CollateralValueCents, long StatedMonthlyIncomeCents);

    /// <summary>
    /// Everything a rule can see. No attribute that is a prohibited basis under ECOA (15 U.S.C. 1691; Regulation B, 12 CFR 1002)
    /// may be added here; a test pins the exact list of properties. A null means the data was not obtained.
    /// </summary>
    public sealed record RuleInputs(
        long LoanAmountCents,
        int TermMonths,
        long CollateralValueCents,
        long StatedMonthlyIncomeCents,
        int? CreditScore,
        int? TradelineCount,
        int? DerogatoryCount,
        int? BankruptcyCount,
        long? MonthlyDebtCents,
        long? VerifiedMonthlyIncomeCents,
        int? EmploymentMonths,
        IdentityMatch? Identity,
        int? FraudAlertCount);

    public sealed record PullResult(string Source, PullStatus Status, int Attempts, int DurationMs, string? Detail);

    public sealed record RuleOutcome(string RuleId, string Name, Verdict Verdict, decimal? Observed, decimal? Limit, string? ReasonCode);

    public sealed record DecisionResult(
        Outcome Outcome,
        string? RiskTier,
        int? AprMinBps,
        int? AprMaxBps,
        long MonthlyPaymentCents,
        IReadOnlyList<RuleOutcome> Rules,
        IReadOnlyList<string> AdverseActionReasons,
        IReadOnlyList<string> Conditions,
        ExceptionKind? Exception,
        IReadOnlyList<string> UnavailableSources);

    /// <summary>The immutable record of one automated decision: enough to replay it.</summary>
    public sealed record DecisionRecord(
        RuleInputs Inputs,
        IReadOnlyList<PullResult> Pulls,
        int RuleSetVersion,
        DecisionResult Result,
        DateTimeOffset DecidedAt);
}
