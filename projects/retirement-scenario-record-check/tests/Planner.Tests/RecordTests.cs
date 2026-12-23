using Planner.Api;
using Xunit;

namespace Planner.Tests;

public class RecordTests
{
    private static readonly DateOnly Today = new(2026, 1, 1);

    private static Checked Run(int person, params string[] resolved)
    {
        var p = Seed.People[person];
        return RecordCheck.Run(LegacyExtract.Parse(p.Extract), p.Payroll, resolved.ToHashSet(), Today);
    }

    [Fact]
    public void The_extract_is_read_by_column()
    {
        var e = LegacyExtract.Parse(Seed.People[0].Extract);
        Assert.Equal(("100417", Plan.Fers, new DateOnly(1970, 6, 15), 1040), (e.Id, e.Plan, e.BirthDate, e.SickLeaveHours));
        Assert.Equal(ServiceKind.Military, e.Service[0].Kind);
        Assert.Null(e.Service[1].End);
        Assert.Equal(108200, e.Salaries[^1].Annual);
    }

    [Theory]
    [InlineData("011", 1)]
    [InlineData("0110041719700615F104002180x\n0219909", 2)]
    [InlineData("0110041719700615F104002180x\n99", 2)]
    public void A_bad_line_is_rejected_with_its_number(string extract, int line)
    {
        var error = Assert.Throws<FormatException>(() => LegacyExtract.Parse(extract));
        Assert.Contains($"line {line}", error.Message);
    }

    [Fact]
    public void Unpaid_military_time_and_a_salary_mismatch_are_found_and_priced()
    {
        var findings = Run(0).Findings;
        Assert.Equal(["Military deposit", "Salary mismatch"], findings.Select(f => f.Kind));
        Assert.All(findings, f => Assert.True(f.Blocking && f.MonthlyEffect > 0 && !f.Resolved));
    }

    [Fact]
    public void Including_the_deposit_moves_the_unreduced_date_earlier()
    {
        var before = Annuity.Milestones(Run(0).Record, Today);
        var after = Annuity.Milestones(Run(0, "deposit-19900903").Record, Today);
        Assert.Equal(new DateOnly(2027, 6, 15), after.Unreduced);
        Assert.True(before.Unreduced > after.Unreduced);
        Assert.True(Run(0, "deposit-19900903").Findings[0].Resolved);
    }

    [Fact]
    public void A_gap_in_the_old_record_is_found()
    {
        var gap = Assert.Single(Run(1).Findings);
        Assert.Equal("gap-19890325", gap.Id);
        Assert.True(gap.MonthlyEffect > 0);
    }

    [Fact]
    public void Temporary_time_is_explained_and_does_not_block_filing()
    {
        var temp = Assert.Single(Run(2).Findings);
        Assert.False(temp.Blocking);
        Assert.Null(temp.Document);
    }
}
