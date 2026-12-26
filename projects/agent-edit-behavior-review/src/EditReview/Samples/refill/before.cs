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
    public static Outcome Decide(RefillRequest r)
    {
        if (r.Plan != Plan.Active)
            return Outcome.Stop;

        if (r.DaysSinceVisit > 365)
            return Outcome.DoctorReview;

        if (r.Hematocrit > 54m)
            return Outcome.Stop;

        if (r.Hematocrit > 50m)
            return Outcome.DoctorReview;

        if (r.DaysOnHand > 7)
            return Outcome.TooEarly;

        if (r.LabAgeDays == null || r.LabAgeDays > 180)
            return Outcome.HoldForLab;

        if (r.Hematocrit == null)
            return Outcome.HoldForLab;

        if (r.Supply == Supply.Days90)
            return Outcome.DoctorReview;

        return Outcome.Ship;
    }
}
