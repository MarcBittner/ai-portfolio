using Coverage;

public class BoardTests
{
    private readonly Board board = Board.Sample();
    private Release Installer => board.Releases[1];
    private Commitment Work(string title) => board.Commitments.Single(c => c.Title == title);

    [Fact]
    public void Absence_of_the_only_owner_blocks_the_release()
    {
        Assert.Equal(Status.AtRisk, board.ReleaseStatus(Installer));
        board.Out.Add("Marek");
        Assert.Equal(Status.Blocked, board.ReleaseStatus(Installer));
        Assert.Contains("Installers", board.ReleaseReason(Installer));
    }

    [Fact]
    public void Pairing_is_refused_while_the_owner_has_no_hours()
    {
        Assert.Contains("Move work off Marek", board.PlanPairing("Installers"));
        Assert.Empty(board.Pairings);
    }

    [Fact]
    public void Moving_work_then_pairing_adds_an_owner_only_after_every_criterion()
    {
        Assert.True(board.Move(Work("Submittal system integration")));
        Assert.Null(board.PlanPairing("Installers"));
        var p = board.Pairings.Single();
        Assert.Equal(("Marek", "Priya"), (p.Owner, p.Learner));
        board.SetCriterion(p, 0, true);
        board.SetCriterion(p, 1, true);
        Assert.Single(board.Owners("Installers"));
        board.SetCriterion(p, 2, true);
        Assert.Equal(2, board.Owners("Installers").Count);
        board.Out.Add("Marek");
        Assert.Equal(Status.AtRisk, board.ReleaseStatus(Installer));
    }

    [Fact]
    public void Work_never_moves_to_someone_without_the_skill_or_the_hours()
    {
        foreach (var c in board.Commitments)
            if (board.TakerFor(c) is { } t)
            {
                Assert.True(t.Level(c.Area) >= 2);
                Assert.True(board.Load(t.Name) + c.Hours <= Board.WeeklyHours);
            }
        Assert.Null(board.TakerFor(Work("Duct sizing add-in: Revit 2026 port")));
    }

    [Fact]
    public void Logging_a_one_to_one_clears_the_overdue_flag_and_keeps_the_note()
    {
        board.LogOneToOne("Marek", "  Pair Priya on installers  ");
        Assert.Equal(0, board.Person("Marek").DaysSinceOneToOne);
        Assert.Equal("Pair Priya on installers", board.Person("Marek").Notes[0]);
    }
}
