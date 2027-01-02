using LineStop;

public class FormulaTests
{
    static Rule Choice(string c) => c switch
    {
        "A" => new("A", 1, 1, false, 9, 11, 40, 80),
        "B" => new("B", 1, 2, false, 9, 11, 40, 80),
        _ => new("C", 1, 2, true, 9, 11, 40, 80),
    };
    static Reading R(decimal tight, decimal turn) => new(tight, turn);

    [Fact]
    public void Unit_0412_under_A_stops() =>
        Assert.Equal(Verdict.Stop, Formula.Judge(Choice("A"), R(6.1m, 22), 1, 0, false).Verdict);

    [Fact]
    public void Unit_0412_under_B_goes_on_with_47_degrees()
    {
        var first = Formula.Judge(Choice("B"), R(6.1m, 22), 1, 0, false);
        Assert.Equal(Verdict.TryAgain, first.Verdict);
        var second = Formula.Judge(Choice("B"), R(10.1m, 25), 2, first.TurnSoFar, false);
        Assert.Equal((Verdict.Go, 47m), (second.Verdict, second.TurnSoFar));
    }

    [Fact]
    public void Unit_0412_under_C_goes_on_and_the_new_screw_starts_its_turn_at_zero()
    {
        var second = Formula.Judge(Choice("C"), R(10.2m, 61), 2, 22, true);
        Assert.Equal((Verdict.Go, 61m), (second.Verdict, second.TurnSoFar));
    }

    [Theory]
    [InlineData("A")]
    [InlineData("B")]
    public void A_crooked_screw_with_the_right_tightness_stops(string c)
    {
        var rule = Choice(c);
        var judged = Formula.Judge(rule, R(10.0m, 18), 1, 0, false);
        if (judged.Verdict == Verdict.TryAgain) judged = Formula.Judge(rule, R(10.3m, 2), 2, judged.TurnSoFar, false);
        Assert.Equal(Verdict.Stop, judged.Verdict);
    }

    [Fact]
    public void A_second_try_on_a_tight_screw_does_not_pass_by_its_tightness()
    {
        var second = Formula.Judge(Choice("B"), R(10.4m, 1), 2, 20, false);
        Assert.Equal((Verdict.Stop, 21m), (second.Verdict, second.TurnSoFar));
    }

    [Theory]
    [InlineData(9, 40, true)]
    [InlineData(11, 80, true)]
    [InlineData(9, 80, true)]
    [InlineData(11, 40, true)]
    [InlineData(8.9, 60, false)]
    [InlineData(11.1, 60, false)]
    [InlineData(10, 39.9, false)]
    [InlineData(10, 80.1, false)]
    public void The_exact_limits_pass_and_a_hair_outside_does_not(double tight, double turn, bool pass) =>
        Assert.Equal(pass ? Verdict.Go : Verdict.Stop,
            Formula.Judge(Choice("A"), R((decimal)tight, (decimal)turn), 1, 0, false).Verdict);

    [Theory]
    [InlineData(null, 60.0)]
    [InlineData(10.0, null)]
    [InlineData(-1.0, 60.0)]
    [InlineData(0.0, 60.0)]
    [InlineData(10.0, -5.0)]
    [InlineData(500.0, 60.0)]
    [InlineData(10.0, 5000.0)]
    public void A_missing_or_senseless_reading_is_refused_and_is_no_pass(double? tight, double? turn) =>
        Assert.Equal(Verdict.Refused,
            Formula.Judge(Choice("A"), new((decimal?)tight, (decimal?)turn), 1, 0, false).Verdict);
}
