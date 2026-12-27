using SafeRepro;
using SafeRepro.Clinic;

namespace SafeRepro.Tests;

public class HandoffTests
{
    private static string Sample(string name) => Source.Read(name + ".hl7");

    private static Kept Only(Handoff h) => Assert.Single(h.Kept);

    [Fact]
    public void ALongNameKeepsOnlyTheLengthOfBothNames()
    {
        var h = new Handoff(Sample("long-name"));
        // 21 + 2 + 11 characters are 34, the label has 30.
        Assert.Equal(("ArgumentOutOfRangeException", "Label"), (h.Original.Kind, h.Original.Method));
        Assert.False(h.Placeholders.Failed);
        Assert.Equal([new("Family name", "21 characters", false), new("Given name", "11 characters", false)], h.Kept);
        Assert.True(h.Outcome!.SameAs(h.Original));
        Assert.Equal(State.Ready, h.State);
        Assert.Contains("ABCDEFGHIJKLMNOPQRSTU^ABCDEFGHIJK", h.Text);
    }

    [Fact]
    public void TheNightTheClocksChangeKeepsTheCalendarRuleAndNeedsASignature()
    {
        var h = new Handoff(Sample("spring-night"));
        Assert.Equal(("ArgumentException", "CollectedUtc"), (h.Original.Kind, h.Original.Method));
        // 9 March 2025 is the second Sunday of March. In 2023 that is 12 March, and the clocks changed then too.
        Assert.Equal(new Kept("Times", "02:25 on the second Sunday of March", true), Only(h));
        Assert.Contains("202303120225", h.Text);
        Assert.Equal(State.NeedsPrivacy, h.State);
        Assert.Equal("", h.Pack);
        Assert.Equal(State.Ready, new Handoff(Sample("spring-night"), signed: true).State);
    }

    [Fact]
    public void ALeapDayStaysALeapDayAndNeedsASignature()
    {
        var h = new Handoff(Sample("leap-day"));
        Assert.Equal(("ArgumentOutOfRangeException", "AgeOn"), (h.Original.Kind, h.Original.Method));
        Assert.Equal(new Kept("Birth date", "born on 29 February", true), Only(h));
        Assert.Contains("|19680229|", h.Text);
        Assert.True(h.Outcome!.SameAs(h.Original));
        Assert.Equal(State.NeedsPrivacy, h.State);
    }

    [Fact]
    public void ANameInTheResultIsGoneFromTheErrorTextToo()
    {
        var h = new Handoff(Sample("name-in-result"));
        Assert.Contains("Delgado", h.Original.Text);
        Assert.Empty(h.Kept);
        Assert.Equal("The input string 'TEST' was not in a correct format.", h.Outcome!.Text);
        Assert.DoesNotContain("Delgado", h.Pack);
        Assert.DoesNotContain("0168", h.Pack);
    }

    [Fact]
    public void ALostFlagNeedsTheAgeAndNotTheBirthday()
    {
        var h = new Handoff(Sample("lost-flag"));
        Assert.Equal("Wrong flag", h.Original.Kind);
        Assert.Equal(new Kept("Birth date", "age 18 on the day of collection", false), Only(h));
        // Collected on 17 May 2023. 18 years and 183 days before is 15 November 2004.
        Assert.Contains("|20041115|", h.Text);
        Assert.Contains("Assert.Equal(\"H\", filed.Rows[0].Flag);", h.Pack);
    }

    [Theory]
    [InlineData("long-name")]
    [InlineData("spring-night")]
    [InlineData("leap-day")]
    [InlineData("name-in-result")]
    [InlineData("lost-flag")]
    public void NothingOfThePatientStandsInThePackAndTheFixFilesTheRealMessage(string name)
    {
        var h = new Handoff(Sample(name), signed: true);
        Assert.Equal(State.Ready, h.State);
        Assert.Empty(h.Leaks);
        var pid = Hl7.Parse(Sample(name));
        foreach (var path in new[] { "PID-3.1", "PID-5.1", "PID-5.2", "PID-7", "PID-11.1", "PID-13", "OBR-2", "OBR-3", "OBR-7", "OBR-16.2", "MSH-10" })
        {
            Assert.DoesNotContain(pid[path], Agent.Prompt(h.Pack), StringComparison.OrdinalIgnoreCase);
        }
        Assert.False(Outcome.Run(pid, withFix: true).Failed);
        Assert.False(Outcome.Run(Hl7.Parse(h.Text), withFix: true).Failed);
    }

    [Fact]
    public void AFieldNobodyThoughtOfIsReplaced()
    {
        var h = new Handoff(Sample("name-in-result") + "\nZPT|1|Marisol Delgado|kept by nobody\nNK1|1|Delgado^Ana|MTH|1260 Alder Court");
        Assert.DoesNotContain("Ana", h.Text);
        Assert.DoesNotContain("nobody", h.Text);
        Assert.Equal(State.Ready, h.State);
    }

    [Fact]
    public void ANameInAFieldThatStaysClosesTheGate()
    {
        var h = new Handoff(Sample("name-in-result").Replace("2823-3^POTASSIUM||hem", "2823-3^POTASSIUM FOR DELGADO||hem"), signed: true);
        Assert.Equal(State.Leak, h.State);
        Assert.Equal(["Delgado"], h.Leaks);
        Assert.Equal("", h.Pack);
    }

    [Fact]
    public void APatientNamedLikeThePlaceholderGetsAnotherPlaceholder()
    {
        var h = new Handoff(Sample("name-in-result").Replace("Delgado", "Test"));
        Assert.Equal(State.Ready, h.State);
        Assert.Contains("SAMPLE", h.Text);
    }

    [Fact]
    public void AFailureThatNeedsTheValueItselfIsNotHandedOver()
    {
        // A stray letter makes this no date for the stand-in, but the intake still reads the first twelve digits: the skipped hour itself.
        var h = new Handoff(Sample("spring-night").Replace("|202503090225|", "|202503090225x|"), signed: true);
        Assert.Equal("CollectedUtc", h.Original.Method);
        Assert.Equal(State.NotPossible, h.State);
        Assert.Equal("", h.Pack);
    }

    [Fact]
    public void ASecondPatientSegmentIsReplacedLikeTheFirst()
    {
        var lines = Sample("leap-day").Trim().Split('\n');
        var h = new Handoff(string.Join("\n", [.. lines, lines[1]]), signed: true);
        Assert.Equal(State.Ready, h.State);
        Assert.Equal(2, h.Text.Split("|19680229|").Length - 1);
    }

    [Fact]
    public void AMessageThatIsFiledIsNoBug()
    {
        var h = new Handoff(Sample("lost-flag").Replace("|20070412|", "|19700412|"));
        Assert.Equal(State.NoFailure, h.State);
        Assert.Equal(55, h.Original.Filed!.Age);
    }

    [Fact]
    public void AnAgeOver89IsNotKept()
    {
        var born = Sample("lost-flag").Replace("|20070412|", "|19290412|");
        var standIn = new StandIn(Hl7.Parse(born));
        var birth = standIn.Groups.Single(g => g.Name == "Birth date");
        Assert.Contains(birth.Levels, l => l.Keeps == "older than 89");
        Assert.DoesNotContain(birth.Levels, l => l.Keeps.Contains("96"));
    }

    [Theory]
    [InlineData("")]
    [InlineData("hello")]
    [InlineData("MSH|^~\\&|A\nX|1")]
    [InlineData("MSH|^~\\&|A\nMSH|^~\\&|B")]
    [InlineData(null)]
    public void WhatIsNoMessageIsSaid(string? text) => Assert.Throws<BadInput>(() => new Handoff(text));

    [Theory]
    [InlineData("MSH|^~\\&|LAB")]
    [InlineData("MSH|^~\\&|LAB\nPID|1||||Müller-Lüdenscheidt^Ann-Kathrin Sophie||19810101\nOBR|1||||||20250101")]
    [InlineData("MSH|^~\\&|LAB\nPID|1||||A^B||00000000\nOBR|1||||||99991231235959\nOBX|1|NM|a||1")]
    [InlineData("MSH|^~\\&|LAB\nPID|1||||A~B^C&D||00010101\nOBR|1||||||000101010000\nOBX|1|NM|a||x")]
    public void OddMessagesEndInAnAnswer(string text)
    {
        var h = new Handoff(text);
        Assert.True(Enum.IsDefined(h.State));
        Assert.Equal(h.State == State.Ready, h.Pack != "");
    }

    [Fact]
    public void TheFailingLineIsTheSameAfterManyRuns()
    {
        var first = Outcome.Run(Hl7.Parse(Sample("long-name")));
        for (var i = 0; i < 2000; i++)
        {
            Assert.True(Outcome.Run(Hl7.Parse(Sample("long-name"))).SameAs(first));
        }
        Assert.Contains("30 - name.Length", Source.Line(first.Line));
    }

    [Theory]
    [InlineData('|', 300)]
    [InlineData('~', 300)]
    [InlineData('&', 300)]
    public void ManyValuesInOneFieldDoNotHoldUpTheServer(char between, int count)
    {
        var clock = System.Diagnostics.Stopwatch.StartNew();
        var h = new Handoff(Sample("long-name") + "\nZZZ|" + string.Join(between, Enumerable.Range(1000, count).Select(i => $"abcdefghijkl{i}")));
        Assert.Equal(State.Ready, h.State);
        Assert.True(clock.Elapsed < TimeSpan.FromSeconds(3), clock.Elapsed.ToString());
    }

    [Fact]
    public void AMessageWithTooManyValuesIsRefusedInWords()
    {
        var e = Assert.Throws<BadInput>(() => new Handoff(Sample("long-name") + "\nZZZ|" + string.Join('~', Enumerable.Range(0, 1400))));
        Assert.Contains($"{Handoff.MostFields}", e.Message);
    }

    [Fact]
    public void EveryPartOfARealTimeNeedsASignature()
    {
        var times = new StandIn(Hl7.Parse(Sample("spring-night"))).Groups.Single(g => g.Name == "Times");
        Assert.Equal(4, times.Levels.Count);
        Assert.All(times.Levels.Skip(1), l => Assert.True(l.NeedsPrivacy, l.Keeps));
    }

    [Fact]
    public void TheTestForTheAgentCountsTheResults()
    {
        Assert.Contains("Assert.Equal(2, filed.Rows.Count);", new Handoff(Sample("long-name")).Pack);
        Assert.Contains("Assert.Single(filed.Rows);", new Handoff(Sample("name-in-result")).Pack);
        var none = string.Join("\n", Sample("long-name").Split('\n').Where(l => !l.StartsWith("OBX", StringComparison.Ordinal)));
        Assert.Contains("Assert.Empty(filed.Rows);", new Handoff(none).Pack);
    }

    [Theory]
    [InlineData("419-555-0168", "4195550168")]
    [InlineData("+1 (419) 555.0168", "4195550168")]
    [InlineData("01/05/1988", "1988-01-05")]
    [InlineData("1988/01/05", "19880105")]
    public void ANumberWrittenInAnotherWayInAFieldThatStaysClosesTheGate(string written, string found)
    {
        var h = new Handoff(Sample("name-in-result").Replace("2823-3^POTASSIUM||hem", $"2823-3^POTASSIUM {written}||hem"), signed: true);
        Assert.Equal(State.Leak, h.State);
        Assert.Contains(found, h.Leaks);
    }

    [Theory]
    [InlineData("|19790322|", "|19800101|")]
    [InlineData("|202506110755|", "|20230517|")]
    [InlineData("|202506110755|", "|202305171200|")]
    public void APatientWithTheDateOfThePlaceholderGetsAnotherDate(string real, string same)
    {
        var h = new Handoff(Sample("long-name").Replace(real, same));
        Assert.Equal(State.Ready, h.State);
        Assert.DoesNotContain(same, h.Text);
    }

    [Theory]
    [InlineData("HH", "H")]
    [InlineData("H", "H")]
    public void ACriticalFlagOfTheLabCountsToo(string sent, string wanted)
    {
        var h = new Handoff(Sample("lost-flag").Replace("|40-130|H|", $"|40-130|{sent}|"));
        Assert.Equal(State.Ready, h.State);
        Assert.Contains($"Assert.Equal(\"{wanted}\", filed.Rows[0].Flag);", h.Pack);
        Assert.False(Outcome.Run(Hl7.Parse(Sample("lost-flag").Replace("|40-130|H|", $"|40-130|{sent}|")), withFix: true).Failed);
    }
}
