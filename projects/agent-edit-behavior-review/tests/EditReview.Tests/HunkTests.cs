using EditReview;

public class HunkTests
{
    const string Old = "a\nb\nc\nd\ne\n";
    const string New = "a\nB\nc\ne\nf\n";

    [Fact]
    public void Three_separate_edits_are_three_hunks()
    {
        var h = Hunks.Diff(Old, New);
        Assert.Equal(3, h.Count);
        Assert.Equal((new[] { "b" }, new[] { "B" }), (h[0].Removed, h[0].Added), (x, y) => x.Item1.SequenceEqual(y.Item1) && x.Item2.SequenceEqual(y.Item2));
        Assert.Equal(["d"], h[1].Removed);
        Assert.Equal(["f"], h[2].Added);
    }

    [Theory]
    [InlineData(new int[] { }, "a\nb\nc\nd\ne\n")]
    [InlineData(new[] { 1 }, "a\nB\nc\nd\ne\n")]
    [InlineData(new[] { 2, 3 }, "a\nb\nc\ne\nf\n")]
    [InlineData(new[] { 1, 2, 3 }, New)]
    public void Any_choice_of_hunks_can_be_applied(int[] keep, string expected) =>
        Assert.Equal(expected, Hunks.Apply(Old, Hunks.Diff(Old, New), keep.ToHashSet()));

    [Fact]
    public void Two_checks_deleted_side_by_side_are_two_edits()
    {
        const string old = "a\nif (x)\n  return 1;\n\nif (y)\n  return 2;\n\nb\n";
        var h = Hunks.Diff(old, "a\n// done above\nb\n");
        Assert.Equal(2, h.Count);
        Assert.Equal("a\nif (x)\n  return 1;\n\n// done above\nb\n", Hunks.Apply(old, h, new HashSet<int> { 2 }));
        Assert.Equal("a\n// done above\nb\n", Hunks.Apply(old, h, new HashSet<int> { 1, 2 }));
    }

    [Fact]
    public void Replaced_code_stays_one_edit() => Assert.Single(Hunks.Diff("a\nb\n\nc\nd\n", "a\nx\ny\nd\n"));

    [Fact]
    public void Windows_line_ends_are_not_a_change() => Assert.Empty(Hunks.Diff("a\r\nb\r\n", "a\nb\n"));
}
