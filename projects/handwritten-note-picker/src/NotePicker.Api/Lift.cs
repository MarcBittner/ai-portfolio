namespace NotePicker.Api;

public record PlayResult(
    string Play, string Name, int Mailed, int Held, double MailedRate, double HeldRate,
    double Lift, double Low, double High, string Verdict);

public static class Lift
{
    // A play with no measured lift still ranks, at the bottom, so it keeps collecting evidence.
    public const double Floor = 0.005;

    public static double Of(PlayHistory h) => Rate(h.MailedMeetings, h.Mailed) - Rate(h.HeldMeetings, h.Held);

    private static double Rate(int n, int of) => of == 0 ? 0 : (double)n / of;

    /// <summary>Difference of two proportions with a 95% normal-approximation interval.</summary>
    public static PlayResult Measure(PlayHistory h)
    {
        var p = Rate(h.MailedMeetings, h.Mailed);
        var q = Rate(h.HeldMeetings, h.Held);
        var se = h.Mailed == 0 || h.Held == 0 ? 1 : Math.Sqrt(p * (1 - p) / h.Mailed + q * (1 - q) / h.Held);
        var (low, high) = (p - q - 1.96 * se, p - q + 1.96 * se);
        var verdict = low > 0 ? "Letters add meetings. Keep sending."
            : high < 0 ? "Letters hurt. Stop."
            : p > q ? "Not proven yet. Keep holding some back."
            : "No sign letters help. Fix the message or drop the play.";
        return new PlayResult(h.Play, Plays.Names[h.Play], h.Mailed, h.Held, p, q, p - q, low, high, verdict);
    }
}
