namespace Underwriting.Tests;

public class RulesEngineTests
{
    [Fact]
    public void A_clean_file_is_approved_with_tier_and_rate_band()
    {
        var r = Samples.Evaluate(Samples.Clean);
        Assert.Equal(Outcome.Approve, r.Outcome);
        Assert.Equal(("A", 699, 899), (r.RiskTier, r.AprMinBps!.Value, r.AprMaxBps!.Value));
        Assert.All(r.Rules, o => Assert.Equal(Verdict.Pass, o.Verdict));
        Assert.Empty(r.AdverseActionReasons);
        Assert.Null(r.Exception);
    }

    [Fact]
    public void A_high_loan_to_value_is_approved_with_a_condition()
    {
        var r = Samples.Evaluate(Samples.Clean with { CollateralValueCents = 1_900_000 });
        Assert.Equal(Outcome.ApproveWithConditions, r.Outcome);
        Assert.Contains(r.Conditions, c => c.Contains("GAP"));
    }

    [Fact]
    public void A_thin_file_is_referred_not_declined()
    {
        var r = Samples.Evaluate(Samples.Clean with { CreditScore = null, TradelineCount = 1 });
        Assert.Equal(Outcome.Refer, r.Outcome);
        Assert.Equal(ExceptionKind.PolicyReferral, r.Exception);
        Assert.Null(r.AprMinBps);
    }

    [Fact]
    public void High_debt_to_income_is_declined_with_its_reason()
    {
        var r = Samples.Evaluate(Samples.Clean with { CreditScore = 700, MonthlyDebtCents = 320_000 });
        Assert.Equal(Outcome.Decline, r.Outcome);
        Assert.Equal(new[] { "DEBT_TO_INCOME" }, r.AdverseActionReasons);
    }

    [Fact]
    public void A_decline_lists_at_most_four_reasons_in_order_of_impact()
    {
        var r = Samples.Evaluate(Samples.Clean with
        {
            CreditScore = 500, BankruptcyCount = 1, DerogatoryCount = 5, MonthlyDebtCents = 600_000, EmploymentMonths = 1,
        });
        Assert.Equal(Outcome.Decline, r.Outcome);
        Assert.Equal(new[] { "CREDIT_SCORE", "BANKRUPTCY", "DELINQUENCY", "DEBT_TO_INCOME" }, r.AdverseActionReasons);
        Assert.All(r.AdverseActionReasons, code => Assert.True(ReasonCodes.All.ContainsKey(code)));
    }

    [Theory]
    [InlineData(579, Outcome.Decline)]
    [InlineData(580, Outcome.Refer)]
    [InlineData(639, Outcome.Refer)]
    [InlineData(640, Outcome.Approve)]
    public void Score_bounds_are_exact(int score, Outcome expected) =>
        Assert.Equal(expected, Samples.Evaluate(Samples.Clean with { CreditScore = score }).Outcome);

    [Fact]
    public void An_identity_mismatch_goes_to_a_person()
    {
        var r = Samples.Evaluate(Samples.Clean with { Identity = IdentityMatch.Mismatch });
        Assert.Equal(Outcome.Refer, r.Outcome);
        Assert.Equal(ExceptionKind.DataConflict, r.Exception);
    }

    [Theory]
    [InlineData(IdentityMatch.Mismatch, 0)]
    [InlineData(IdentityMatch.Match, 1)]
    public void Doubtful_identity_is_never_an_automatic_decline(IdentityMatch identity, int alerts)
    {
        var r = Samples.Evaluate(Samples.Clean with { Identity = identity, FraudAlertCount = alerts, MonthlyDebtCents = 600_000 });
        Assert.Equal((Outcome.Refer, ExceptionKind.DataConflict), (r.Outcome, r.Exception!.Value));
        Assert.Contains(r.Rules, o => o.Verdict == Verdict.Fail);
        Assert.Empty(r.AdverseActionReasons);
    }

    [Fact]
    public void A_decline_never_rests_on_disputed_income()
    {
        var r = Samples.Evaluate(Samples.Clean with { VerifiedMonthlyIncomeCents = 400_000, MonthlyDebtCents = 150_000 });
        Assert.Equal((Outcome.Refer, ExceptionKind.DataConflict), (r.Outcome, r.Exception!.Value));
        Assert.Contains(r.Rules, o => o.Verdict == Verdict.Fail && o.ReasonCode == "DEBT_TO_INCOME");
        Assert.Empty(r.AdverseActionReasons);
    }

    [Fact]
    public void A_fail_that_does_not_depend_on_income_still_declines_despite_an_income_conflict()
    {
        var r = Samples.Evaluate(Samples.Clean with { VerifiedMonthlyIncomeCents = 500_000, BankruptcyCount = 1 });
        Assert.Equal(Outcome.Decline, r.Outcome);
        Assert.NotEmpty(r.AdverseActionReasons);
    }

    [Fact]
    public void A_broken_rule_set_decides_nothing()
    {
        var good = Samples.Rules;
        var first = good.Rules[0];
        var broken = new[]
        {
            good with { Rules = [first with { ReasonCode = "MADE_UP" }] },
            good with { Rules = [first, first with { Rank = 99 }] },
            good with { Rules = [first, first with { Id = "OTHER" }] },
            good with { Rules = [first with { DeclineBound = 700, ReferBound = 600 }] },
            good with { Rules = [first with { DeclineBound = null, ReferBound = null }] },
            good with { Rules = [first with { ConditionBound = 700 }] },
            good with { Tiers = [new RiskTier("A", 700, 900, 800)] },
        };
        Assert.All(broken, set => Assert.Throws<InvalidOperationException>(() => RulesEngine.Evaluate(set, Samples.Clean, [])));
        Assert.All(SeedRuleSets.All, set => set.Validate());
    }

    [Fact]
    public void Stated_income_far_from_verified_income_is_a_conflict()
    {
        var r = Samples.Evaluate(Samples.Clean with { VerifiedMonthlyIncomeCents = 500_000 });
        Assert.Equal(ExceptionKind.DataConflict, r.Exception);
    }

    [Fact]
    public void Missing_bureau_data_is_an_exception_never_a_default()
    {
        var blind = Samples.Clean with { CreditScore = null, TradelineCount = null, DerogatoryCount = null, BankruptcyCount = null, MonthlyDebtCents = null };
        var r = Samples.Evaluate(blind, "credit-bureau");
        Assert.Equal(Outcome.Refer, r.Outcome);
        Assert.Equal(ExceptionKind.PullFailure, r.Exception);
        Assert.Equal(new[] { "credit-bureau" }, r.UnavailableSources);
        Assert.All(r.Rules.Where(o => o.Observed is null), o => Assert.Equal(Verdict.Refer, o.Verdict));
    }

    [Fact]
    public void A_failed_pull_refers_even_when_another_rule_fails()
    {
        var r = Samples.Evaluate(Samples.Clean with { LoanAmountCents = 8_000_000, Identity = null }, "identity");
        Assert.Equal(Outcome.Refer, r.Outcome);
        Assert.Contains(r.Rules, o => o.Verdict == Verdict.Fail);
        Assert.Empty(r.AdverseActionReasons);
    }

    [Fact]
    public void Replaying_the_same_inputs_gives_the_same_result()
    {
        var first = Samples.Evaluate(Samples.Clean with { CreditScore = 610, MonthlyDebtCents = 250_000 });
        var again = Samples.Evaluate(Samples.Clean with { CreditScore = 610, MonthlyDebtCents = 250_000 });
        Assert.Equal(RulesEngine.Fingerprint(first), RulesEngine.Fingerprint(again));
        Assert.NotEqual(RulesEngine.Fingerprint(first), RulesEngine.Fingerprint(Samples.Evaluate(Samples.Clean)));
    }

    [Fact]
    public void The_rule_set_in_effect_on_the_day_decides()
    {
        var before = RuleSet.InEffect(SeedRuleSets.All, new DateTimeOffset(2026, 10, 31, 0, 0, 0, TimeSpan.Zero));
        var after = RuleSet.InEffect(SeedRuleSets.All, Samples.Now);
        Assert.Equal((1, 2), (before.Version, after.Version));
        var borderline = Samples.Clean with { MonthlyDebtCents = 240_000 };
        Assert.Equal(Outcome.ApproveWithConditions, RulesEngine.Evaluate(before, borderline, []).Outcome);
        Assert.Equal(Outcome.Refer, RulesEngine.Evaluate(after, borderline, []).Outcome);
    }

    [Fact]
    public void An_empty_rule_set_approves_nothing() =>
        Assert.Throws<InvalidOperationException>(() => RulesEngine.Evaluate(Samples.Rules with { Rules = [] }, Samples.Clean, []));

    [Fact]
    public void Rule_inputs_hold_no_prohibited_basis()
    {
        // ECOA / Regulation B: race, color, religion, national origin, sex, marital status, age and public-assistance
        // income must not drive credit decisions. Any new input has to be added here on purpose.
        var allowed = new[]
        {
            "BankruptcyCount", "CollateralValueCents", "CreditScore", "DerogatoryCount", "EmploymentMonths", "FraudAlertCount",
            "Identity", "LoanAmountCents", "MonthlyDebtCents", "StatedMonthlyIncomeCents", "TermMonths", "TradelineCount",
            "VerifiedMonthlyIncomeCents",
        };
        Assert.Equal(allowed, typeof(RuleInputs).GetProperties().Select(p => p.Name).Order(StringComparer.Ordinal));
    }
}
