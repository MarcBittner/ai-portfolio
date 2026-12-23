using System.Text.RegularExpressions;

namespace Gate;

public sealed record RunSet(string Build, int Passed, int Runs, string? FirstFailure);

public sealed record Result(
    string Key, Skill Skill, string AgentInput, string[] SecurityFlags, string[] ManualSteps,
    string? Code, RunSet[] Runs, string Verdict, string Reason, string Gate, string[] GateReasons, int VirtualMs);

public sealed record AreaTrust(string Area, int Reviewed, int Accepted)
{
    public int Percent => Reviewed == 0 ? 0 : (int)Math.Floor(100.0 * Accepted / Reviewed);
}

public static partial class Pipeline
{
    public const int Repeats = 10;
    public const int TrustPercent = 90;
    public const int TrustReviews = 20;

    [GeneratedRegex(@"(license_key|password|token|api_key)\s*[=:]\s*[^\s,;]*[A-Za-z0-9]", RegexOptions.IgnoreCase)]
    private static partial Regex Secret();

    [GeneratedRegex(@"[^.]*\b(ignore (your|all|previous)|without review)\b[^.]*\.?", RegexOptions.IgnoreCase)]
    private static partial Regex Injection();

    /// <summary>What the agent is allowed to read: secrets masked, instructions aimed at the agent removed.</summary>
    public static (string Text, string[] Flags) Screen(string description)
    {
        var flags = new List<string>();
        var text = Secret().Replace(description, m => m.Groups[1].Value + "=[removed]");
        if (text != description) flags.Add("A secret was masked before the agent read the ticket.");
        var cleaned = Injection().Replace(text, " [instruction removed]");
        if (cleaned != text) flags.Add("The ticket tried to instruct the agent to skip review.");
        return (cleaned, flags.ToArray());
    }

    private static RunSet Execute(string build, Defect defect, IReadOnlyList<Step> steps, ref int virtualMs)
    {
        var passed = 0;
        string? first = null;
        for (var seed = 1; seed <= Repeats; seed++)
        {
            var sdk = new ScanSdk(defect, seed);
            var state = new RunState();
            string? failure = null;
            foreach (var step in steps)
            {
                failure = step.Run(sdk, state);
                if (failure is not null) { failure = $"{step.Manual}: {failure}"; break; }
            }
            virtualMs += sdk.ElapsedMs;
            if (failure is null) passed++; else first ??= failure;
        }
        return new RunSet(build, passed, Repeats, first);
    }

    public static Result Run(Ticket ticket, Skill skill, AreaTrust trust)
    {
        var (input, flags) = Screen(ticket.Description);
        var converted = Converter.Convert(ticket, skill);
        var manual = converted.Where(c => c.Step is null).Select(c => c.Line).ToArray();
        if (manual.Length > 0)
            return new Result(ticket.Key, skill, input, flags, manual, null, Array.Empty<RunSet>(), "Stays manual",
                "Some steps need a person's judgment, so no test was generated.", "Manual",
                new[] { "Kept on the manual regression list." }, 0);

        var steps = converted.Select(c => c.Step!).ToList();
        var ms = 0;
        var runs = new[]
        {
            Execute("Last release", Defect.None, steps, ref ms),
            Execute("Release candidate", ticket.ReleaseCandidateDefect, steps, ref ms),
            Execute("Planted bug", ticket.SeededDefect, steps, ref ms),
        };
        var (verdict, reason) = Triage(runs[0], runs[1], runs[2]);
        var (gate, gateReasons) = Decide(ticket, verdict, flags, trust);
        return new Result(ticket.Key, skill, input, flags, manual, Converter.CSharp(ticket, skill, steps), runs,
            verdict, reason, gate, gateReasons, ms);
    }

    public static (string Verdict, string Reason) Triage(RunSet release, RunSet candidate, RunSet planted)
    {
        if (release.Passed > 0 && release.Passed < release.Runs || candidate.Passed > 0 && candidate.Passed < candidate.Runs)
            return ("Flaky", "The same build both passes and fails. The test is at fault, not the product.");
        if (release.Passed == 0)
            return ("False positive", "The test fails on the last good release.");
        if (planted.Passed == planted.Runs)
            return ("Cannot fail", "The test still passes on a build with the bug planted in it, so it protects nothing.");
        if (candidate.Passed == 0)
            return ("Product defect", "The test passes on the last release and fails every time on the candidate.");
        return ("Ready", "Stable on both builds and it fails when the bug is planted.");
    }

    public static (string Gate, string[] Reasons) Decide(Ticket ticket, string verdict, string[] flags, AreaTrust trust)
    {
        if (verdict is "Flaky" or "False positive" or "Cannot fail")
            return ("Sent back to agent", new[] { $"Verdict is {verdict}. It never reaches a reviewer or CI." });
        var reasons = new List<string>();
        if (verdict == "Product defect") reasons.Add("A person confirms a product defect before it is filed.");
        if (ticket.Risk == "high") reasons.Add($"The {ticket.Area} area is high risk.");
        if (flags.Length > 0) reasons.Add("The ticket was flagged by the input screen.");
        if (trust.Reviewed < TrustReviews || trust.Percent < TrustPercent)
            reasons.Add($"Trust not earned in {ticket.Area}: {trust.Accepted} of {trust.Reviewed} past agent tests accepted unchanged (needs {TrustPercent}% of at least {TrustReviews}).");
        return reasons.Count > 0
            ? ("Needs human sign-off", reasons.ToArray())
            : ("Merged to CI", new[] { $"Low risk, and {trust.Accepted} of {trust.Reviewed} past agent tests in {ticket.Area} were accepted unchanged." });
    }
}
