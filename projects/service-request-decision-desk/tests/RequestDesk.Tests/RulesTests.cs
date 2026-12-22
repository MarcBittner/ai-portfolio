using NUnit.Framework;
using RequestDesk.Api.Domain;

namespace RequestDesk.Tests;

public class RulesTests
{
    private static readonly DateOnly Friday = new(2026, 3, 6);

    private static ServiceRequest Request(params string[] required) => new()
    {
        Id = 1, Participant = "Rosa Medina", Service = "Home care hours", Ask = "More help", Received = Friday, Required = required,
    };

    [Test]
    public void DeadlineCountsCalendarDaysWhereTheOldPageSkippedWeekends()
    {
        Assert.That(Clock.Due(Friday, false), Is.EqualTo(new DateOnly(2026, 3, 9)));
        Assert.That(Clock.LegacyDue(Friday, false), Is.EqualTo(new DateOnly(2026, 3, 11)));
        Assert.That(Clock.Due(Friday, true), Is.EqualTo(new DateOnly(2026, 3, 14)));
    }

    [Test]
    public void NoDecisionUntilEveryRequiredReviewIsSigned()
    {
        var r = Request("Nursing", "Social work");
        Rules.Sign(r, "Nursing");
        Assert.That(() => Rules.Decide(r, true, null, Friday), Throws.TypeOf<RuleException>().With.Message.Contains("Social work"));
        Rules.Sign(r, "Social work");
        Rules.Decide(r, true, null, Friday);
        Assert.That(r.Status, Is.EqualTo("approved"));
        Assert.That(() => Rules.Decide(r, false, "no", Friday), Throws.TypeOf<RuleException>());
    }

    [Test]
    public void DenialNeedsAReason() =>
        Assert.That(() => Rules.Decide(Request(), false, " ", Friday), Throws.TypeOf<RuleException>());

    [Test]
    public void ExtensionNeedsAReasonHappensOnceAndNotAfterTheDeadline()
    {
        var r = Request();
        Assert.That(() => Rules.Extend(r, "", Friday), Throws.TypeOf<RuleException>());
        Assert.That(() => Rules.Extend(r, "home visit", Friday.AddDays(4)), Throws.TypeOf<RuleException>());
        Rules.Extend(r, "home visit", Friday);
        Assert.That(() => Rules.Extend(r, "again", Friday), Throws.TypeOf<RuleException>());
    }
}
