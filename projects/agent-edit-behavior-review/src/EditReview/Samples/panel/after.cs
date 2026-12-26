namespace Clinic.Labs;

public enum Panel { Baseline, FollowUp, Annual, None }

public static class LabPanel
{
    public static Panel Pick(bool onTreatment, int? weeksSinceLastPanel, int weeksOnTreatment)
    {
        var followUpWeeks = weeksOnTreatment < 12 ? 6 : 26;

        return (onTreatment, weeksSinceLastPanel) switch
        {
            (_, null) => Panel.Baseline,
            (false, >= 52) => Panel.Annual,
            (true, var weeks) when weeks >= followUpWeeks => Panel.FollowUp,
            _ => Panel.None,
        };
    }
}
