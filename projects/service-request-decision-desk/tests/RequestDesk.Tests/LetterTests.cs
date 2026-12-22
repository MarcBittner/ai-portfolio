using NUnit.Framework;
using RequestDesk.Api.Domain;

namespace RequestDesk.Tests;

public class LetterTests
{
    private sealed class Fake(string? reply) : IModel
    {
        public string Sent { get; private set; } = "";

        public Task<(string Text, string Label)?> Complete(string system, string prompt)
        {
            Sent = system + prompt;
            return Task.FromResult<(string, string)?>(reply is null ? null : (reply, "test model"));
        }
    }

    private static ServiceRequest Denied() => new()
    {
        Id = 1, Participant = "Rosa Medina", Service = "Home care hours", Ask = "More help", Received = new(2026, 3, 6),
        Required = [], Status = "denied", DenialReason = "Current hours cover the tasks assessed",
    };

    private const string Good = "Dear [NAME],\n\nYour request for home care hours was not approved. You may appeal.\n\nYour care team";

    [Test]
    public async Task NameIsNeverSentToTheModelButIsInTheLetter()
    {
        var model = new Fake(Good);
        var draft = await Letters.Write(Denied(), model);
        Assert.That(model.Sent, Does.Not.Contain("Rosa").And.Not.Contain("Medina"));
        Assert.That(draft.Text, Does.StartWith("Dear Rosa,"));
        Assert.That(draft.Source, Does.Contain("test model"));
    }

    [TestCase("Dear [NAME], your home care hours request was not approved.", "appeal")]
    [TestCase("Dear [NAME], your home care hours request is approved. You may appeal.", "not approved")]
    [TestCase("Dear [NAME], home care hours was not approved (I10.9). You may appeal.", "diagnosis code")]
    [TestCase("Dear [NAME], home care hours was not approved. Appeal at 555-0100.", "phone number")]
    public async Task BadDraftFallsBackToTheTemplate(string reply, string why)
    {
        var draft = await Letters.Write(Denied(), new Fake(reply));
        Assert.That(draft.Source, Does.Contain("rejected").And.Contain(why));
        Assert.That(Letters.Problems(draft.Text.Replace("Rosa", "[NAME]"), Denied()), Is.Empty);
    }

    [Test]
    public async Task ModelDownStillGivesALetter()
    {
        var draft = await Letters.Write(Denied(), new Fake(null));
        Assert.That(draft.Text, Does.Contain("appeal"));
    }
}
