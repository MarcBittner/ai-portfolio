using LineStop;

public class GeneratorTests
{
    [Fact]
    public void The_240_are_the_same_twice_and_another_seed_differs()
    {
        var units = Generator.Units(Model.DevSeed);
        Assert.Equal(240, units.Count);
        Assert.All(units.GroupBy(u => u.Cause), g => Assert.Equal(40, g.Count()));
        Assert.Equal(units, Generator.Units(Model.DevSeed));
        Assert.NotEqual(units, Generator.Units(Model.PageSeed));
    }

    [Fact]
    public void Every_first_reading_is_bad() =>
        Assert.All(Generator.Units(Model.DevSeed), u => Assert.False(
            u.First.Tightness is >= 9 and <= 11 && u.First.Turn is >= 40 and <= 80));
}
