using System.Text.Json;
using PumpHistory;
using Xunit;

public class RulesTests
{
    static readonly DateTimeOffset Now = new(2026, 3, 10, 12, 0, 0, TimeSpan.Zero);

    static Upload One(object record) =>
        new("PUMP-000101", "patient-101", [JsonSerializer.SerializeToElement(record)]);

    [Fact, Trait("req", "REQ-03")]
    public void UnknownRecordTypeRejectsTheBatch() =>
        Assert.Contains("unknown type", Rules.Parse(One(new { seq = 1, type = "suspend", at = Now, value = 1 }), 1, Now).Error);

    [Theory, Trait("req", "REQ-03")]
    [InlineData(19)]
    [InlineData(601)]
    public void GlucoseOutsideTheSensorRangeIsRejected(int value) =>
        Assert.Contains("sensor range", Rules.Parse(One(new { seq = 1, type = "cgm", at = Now, value }), 1, Now).Error);

    [Fact, Trait("req", "REQ-03")]
    public void APumpClockAheadOfTheServerIsRejected() =>
        Assert.Contains("future", Rules.Parse(One(new { seq = 1, type = "cgm", at = Now.AddHours(1), value = 100 }), 1, Now).Error);

    [Fact, Trait("req", "REQ-04")]
    public void MillimolesNeedParserVersionTwo()
    {
        var upload = One(new { seq = 1, type = "cgm", at = Now, value = 5.5, unit = "mmol/L" });
        Assert.Contains("not supported", Rules.Parse(upload, 1, Now).Error);
        Assert.Equal(99, Rules.Parse(upload, 2, Now).Events.Single().Value);
    }

    [Fact, Trait("req", "REQ-06")]
    public void RangeSharesUseTheInclusiveBand()
    {
        var readings = Enumerable.Range(0, 288)
            .Select(i => (Now.AddMinutes(5 * i), i < 72 ? 60.0 : i < 216 ? (i % 2 == 0 ? 70.0 : 180.0) : 181.0)).ToList();
        var s = Rules.Summarise(readings);
        Assert.Equal((25.0, 50.0, 25.0), (s.Below, s.InRange, s.Above));
    }

    [Fact, Trait("req", "REQ-07")]
    public void NoPercentagesBelowSeventyPercentCoverage()
    {
        var s = Rules.Summarise(Enumerable.Range(0, 100).Select(i => (Now.AddMinutes(5 * i), 100.0)).ToList());
        Assert.False(s.Enough);
        Assert.Null(s.InRange);
    }
}
