using Clinic.Labs;
using Xunit;

public class LabPanelTests
{
    [Fact]
    public void First_panel_is_the_baseline() =>
        Assert.Equal(Panel.Baseline, LabPanel.Pick(onTreatment: true, weeksSinceLastPanel: null, weeksOnTreatment: 0));

    [Fact]
    public void Early_treatment_is_followed_up_after_six_weeks() =>
        Assert.Equal(Panel.FollowUp, LabPanel.Pick(onTreatment: true, weeksSinceLastPanel: 6, weeksOnTreatment: 8));

    [Fact]
    public void Stable_treatment_waits_longer() =>
        Assert.Equal(Panel.None, LabPanel.Pick(onTreatment: true, weeksSinceLastPanel: 10, weeksOnTreatment: 40));
}
