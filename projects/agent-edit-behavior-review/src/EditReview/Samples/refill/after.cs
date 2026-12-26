namespace Clinic.Refills;

public enum Plan { Active, PastDue, Paused }

public enum Supply { Days30, Days90 }

public enum Outcome { Ship, TooEarly, HoldForLab, DoctorReview, Stop }

public record RefillRequest(
    Plan Plan,
    Supply Supply,
    int DaysOnHand,
    int DaysSinceVisit,
    int? LabAgeDays,
    decimal? Hematocrit);

public static class RefillPolicy
{
    private const int VisitLimitDays = 365;

    public static Outcome Decide(RefillRequest r)
    {
        if (r.Plan != Plan.Active)
            return Outcome.Stop;

        if (r.DaysSinceVisit > VisitLimitDays)
            return Outcome.DoctorReview;

        if (r.Hematocrit > 54m)
            return Outcome.Stop;

        if (r.Hematocrit > 50m)
            return Outcome.DoctorReview;

        if (r.DaysOnHand >= 7)
            return Outcome.TooEarly;

        var labLimitDays = r.Supply == Supply.Days90 ? 90 : 180;
        if (r.LabAgeDays is not { } labAge || labAge > labLimitDays)
            return Outcome.HoldForLab;

        // From here on there is a recent lab result.
        return Outcome.Ship;
    }
}
