namespace Desk.Domain;

public record Window(long Good, long Total)
{
    public double ErrorRate => Total == 0 ? 0 : (double)(Total - Good) / Total;
}

public enum Decision { Healthy, Ticket, Page }

public record Assessment(Decision Decision, double Burn5m, double Burn1h, double Burn6h, double Burn30m, double BudgetLeft, string Reason);

public static class BurnRate
{
    // Multiwindow, multi-burn-rate thresholds from the Google SRE Workbook, "Alerting on SLOs".
    public const double PageAt = 14.4;
    public const double TicketAt = 6;

    public static Assessment Assess(double target, Window m5, Window m30, Window h1, Window h6, Window d30)
    {
        var allowed = 1 - target;
        double b5 = m5.ErrorRate / allowed, b30 = m30.ErrorRate / allowed, b1 = h1.ErrorRate / allowed, b6 = h6.ErrorRate / allowed;
        var left = 1 - d30.ErrorRate / allowed;

        var (decision, reason) =
            b1 >= PageAt && b5 >= PageAt ? (Decision.Page, $"Burning {b1:0.#}x budget over 1 hour and still {b5:0.#}x over 5 minutes (page at {PageAt}x)") :
            b6 >= TicketAt && b30 >= TicketAt ? (Decision.Ticket, $"Burning {b6:0.#}x budget over 6 hours and still {b30:0.#}x over 30 minutes (ticket at {TicketAt}x)") :
            b1 >= PageAt ? (Decision.Healthy, "Spike in the last hour has already stopped, so nobody is woken") :
            (Decision.Healthy, "Within budget");

        return new Assessment(decision, b5, b1, b6, b30, left, reason);
    }
}
