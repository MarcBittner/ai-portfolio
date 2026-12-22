namespace RequestDesk.Api.Domain;

public static class Clock
{
    // Modelled on the PACE service determination timeframe, 42 CFR 460.121: 3 calendar days, extendable by up to 5.
    public static DateOnly Due(DateOnly received, bool extended) => received.AddDays(extended ? 8 : 3);

    // Faithful port of legacy/ServiceRequest.aspx.cs, kept only so the rewrite can be compared with it.
    public static DateOnly LegacyDue(DateOnly received, bool extended)
    {
        var due = received;
        for (var days = extended ? 8 : 3; days > 0;)
        {
            due = due.AddDays(1);
            if (due.DayOfWeek is not (DayOfWeek.Saturday or DayOfWeek.Sunday)) days--;
        }
        return due;
    }
}
