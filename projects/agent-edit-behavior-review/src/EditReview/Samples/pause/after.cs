using System;

namespace Clinic.Membership;

public static class PauseRefund
{
    public static decimal For(decimal price, int daysUsed, bool alreadyPaidOut)
    {
        if (daysUsed <= 3)
            return price;

        if (alreadyPaidOut || daysUsed >= 30)
            return 0m;

        var unused = price * (30 - daysUsed) / 30;

        return Math.Round(unused, 2);
    }
}
