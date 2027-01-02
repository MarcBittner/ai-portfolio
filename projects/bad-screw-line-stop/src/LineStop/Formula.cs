using System.Globalization;

namespace LineStop;

public enum Verdict { Go, TryAgain, Stop, Refused }

/// <summary>One choice as data: how many tries, whether a new screw goes in, and the limits.</summary>
public sealed record Rule(string Choice, int Version, int MaxTries, bool NewScrew,
    decimal TightMin, decimal TightMax, decimal TurnMin, decimal TurnMax);

public sealed record Judgement(Verdict Verdict, decimal TurnSoFar, string Reason);

public static class Formula
{
    public static Judgement Judge(Rule rule, Reading reading, int tryNo, decimal turnBefore, bool newScrew)
    {
        // No screwdriver reads beyond these; such a value is a fault of the tool, never a pass.
        if (reading.Tightness is not (> 0 and <= 50) || reading.Turn is not (>= 0 and <= 1000))
            return new(Verdict.Refused, turnBefore, "The reading is missing or cannot be right, so it counts as no reading.");

        var tight = reading.Tightness.Value;
        // The same screw goes on turning from where it stopped; a new screw starts at zero.
        var turn = newScrew ? reading.Turn.Value : turnBefore + reading.Turn.Value;

        var wrong = new List<string>();
        if (tight < rule.TightMin) wrong.Add($"not tight enough ({N(tight)}, must be {N(rule.TightMin)} to {N(rule.TightMax)})");
        if (tight > rule.TightMax) wrong.Add($"too tight ({N(tight)}, must be {N(rule.TightMin)} to {N(rule.TightMax)})");
        if (turn < rule.TurnMin) wrong.Add($"turned too little ({N(turn)} degrees, must be {N(rule.TurnMin)} to {N(rule.TurnMax)})");
        if (turn > rule.TurnMax) wrong.Add($"turned too far ({N(turn)} degrees, must be {N(rule.TurnMin)} to {N(rule.TurnMax)})");

        if (wrong.Count == 0)
            return new(Verdict.Go, turn, $"Tightness {N(tight)} and turn {N(turn)} degrees are both within limits.");
        var why = $"The screw is {string.Join(" and ", wrong)}.";
        return new(tryNo < rule.MaxTries ? Verdict.TryAgain : Verdict.Stop, turn, why);
    }

    static string N(decimal d) => d.ToString("0.#", CultureInfo.InvariantCulture);
}
