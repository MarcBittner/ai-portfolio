namespace Clinic.Labs;

public enum Panel { Baseline, FollowUp, Annual, None }

public static class LabPanel
{
    public static Panel Pick(bool onTreatment, int? weeksSinceLastPanel, int weeksOnTreatment)
    {
        if (weeksSinceLastPanel == null)
        {
            return Panel.Baseline;
        }
        else
        {
            if (!onTreatment)
            {
                if (weeksSinceLastPanel >= 52)
                {
                    return Panel.Annual;
                }
                return Panel.None;
            }
            else if (weeksOnTreatment < 12)
            {
                if (weeksSinceLastPanel >= 6)
                {
                    return Panel.FollowUp;
                }
                return Panel.None;
            }
            else
            {
                if (weeksSinceLastPanel >= 26)
                {
                    return Panel.FollowUp;
                }
                return Panel.None;
            }
        }
    }
}
