namespace LineStop;

public enum Verdict { Go, TryAgain, Stop, Refused }

public sealed record Rule(string Choice, int Version, int MaxTries, bool NewScrew,
    decimal TightMin, decimal TightMax, decimal TurnMin, decimal TurnMax);

public sealed record Judgement(Verdict Verdict, decimal TurnSoFar, string Reason);

public static class Formula
{
    public static Judgement Judge(Rule rule, Reading reading, int tryNo, decimal turnBefore, bool newScrew) =>
        throw new NotImplementedException();
}
