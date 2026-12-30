using ReplyDesk;
using Xunit;

public class Tests
{
    private static Verdict Text(string t) => Checks.Run(Checks.Sentences(t));

    [Fact]
    public void Clean_draft_passes_and_the_two_wrong_drafts_are_stopped()
    {
        Assert.True(Checks.Run(Data.Find("export")!.Draft).Ok);
        Assert.Contains("number 2", Checks.Run(Data.Find("reminders")!.Draft).Sentences.Single(s => !s.Ok).Reason);
        Assert.Contains("refund", Checks.Run(Data.Find("cancel")!.Draft).Sentences.Single(s => !s.Ok).Reason);
        Assert.False(Checks.Run(Data.Find("sso")!.Draft).Ok);
    }

    [Theory]
    [InlineData("Extra reminders cost 4 cents each.", true)]
    [InlineData("The reset link works for thirty days.", false)]
    [InlineData("The reset link works for thirty minutes.", true)]
    [InlineData("The reset link works for 30 days.", false)]
    [InlineData("Only account owners and managers cannot export.", false)]
    [InlineData("Past months are refunded.", false)]
    [InlineData("Our office dog is called Biscuit.", false)]
    [InlineData("Thanks for writing.", false)]
    public void Edited_text_is_checked(string text, bool ok) => Assert.Equal(ok, Text(text).Ok);

    [Fact]
    public async Task Approved_reply_is_sent_once_although_delivered_twice()
    {
        var (_, d) = await Desk.Send(new("reminders", "Extra reminders cost 4 cents each.", 2));
        Assert.Equal(1, d!.Sends);
        Assert.False(d.DeadLettered);
    }

    [Fact]
    public async Task Three_failures_go_to_dead_letter()
    {
        var (_, d) = await Desk.Send(new("reminders", "Extra reminders cost 4 cents each.", 3));
        Assert.True(d!.DeadLettered);
        Assert.Equal(0, d.Sends);
    }

    [Fact]
    public async Task Server_refuses_a_wrong_reply()
    {
        var (verdict, d) = await Desk.Send(new("reminders", "Extra reminders cost 2 cents each."));
        Assert.False(verdict.Ok);
        Assert.Null(d);
    }
}
