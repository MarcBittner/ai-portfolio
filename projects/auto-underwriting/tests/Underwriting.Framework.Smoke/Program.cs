using System;
using System.Linq;
using Underwriting.Contracts;

// Runs the rules engine on the real .NET Framework 4.8 runtime (Windows CI job) and exits non-zero on any failed check.
internal static class Program
{
    static int failures;

    static void Check(string name, bool ok)
    {
        Console.WriteLine((ok ? "PASS " : "FAIL ") + name);
        if (!ok) failures++;
    }

    static int Main()
    {
        var framework = System.Runtime.InteropServices.RuntimeInformation.FrameworkDescription;
        Console.WriteLine("Runtime: " + framework);
        Check("running on .NET Framework", framework.StartsWith(".NET Framework", StringComparison.Ordinal));
        Check("amortised payment", Calculations.MonthlyPaymentCents(1_800_000, 899, 60) == 37357);
        Check("ratio rounds half-up", Calculations.Ratio(43005, 100000) == 0.4301m);

        var rules = RuleSet.InEffect(SeedRuleSets.All, new DateTimeOffset(2026, 12, 9, 0, 0, 0, TimeSpan.Zero));
        var clean = new RuleInputs(1_800_000, 60, 2_200_000, 700_000, 765, 9, 0, 0, 90_000, 700_000, 48, IdentityMatch.Match, 0);
        var approved = RulesEngine.Evaluate(rules, clean, new string[0]);
        Check("clean file approved, tier A", approved.Outcome == Outcome.Approve && approved.RiskTier == "A");
        var declined = RulesEngine.Evaluate(rules, clean with { MonthlyDebtCents = 320_000 }, new string[0]);
        Check("high debt-to-income declined", declined.Outcome == Outcome.Decline && declined.AdverseActionReasons.Single() == "DEBT_TO_INCOME");
        var blind = RulesEngine.Evaluate(rules, clean with { CreditScore = null }, new[] { "credit-bureau" });
        Check("missing data refers", blind.Outcome == Outcome.Refer && blind.Exception == ExceptionKind.PullFailure);
        return failures == 0 ? 0 : 1;
    }
}
