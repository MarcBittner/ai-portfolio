using System.Net;
using System.Text;
using Xunit;

namespace HandoffCall.Tests;

public class InputTests
{
    public static readonly string SampleText = new StreamReader(typeof(Workspace).Assembly.GetManifestResourceStream("sample.json")!).ReadToEnd();
    static Workspace Sample => Intake.Workspace(SampleText);
    static Capability Drain => Sample.Capabilities[0];

    const string Log = """
        commit 9999999aaaa
        Author: Ines <ines@example.com>
        Date:   Tue Jan 5 10:00:00 2027 -0800

            Tidy up

        src/Broker/Lease.cs

        commit 0c96ab4bbbb
        Author: agent-44 <a@example.com>
        Date:   Wed Dec 23 10:00:00 2026 -0800

            Correct the wording

        web/settings.html
        """;

    [Fact]
    public void A_plain_git_log_is_turned_round_and_only_newer_commits_are_added()
    {
        var c = GitLog.Append(Drain, Log).Commits;
        Assert.Equal(Drain.Commits.Count + 1, c.Count);
        Assert.Equal(("9999999", "Ines", "Tidy up"), (c[^1].Id, c[^1].By, c[^1].Summary));
        Assert.Equal(["src/Broker/Lease.cs"], c[^1].Files);
        Assert.DoesNotContain("@", c[^1].By);
    }

    [Fact]
    public void The_one_line_layout_is_read_too()
    {
        var c = GitLog.Parse("abc1234|2027-01-05|agent-41|fixes A3: warm hosts\nsrc/Drain/Planner.cs\n\nabc1235|2027-01-06|Ines|docs\ndocs/runbook.md\n");
        Assert.Equal(["abc1234", "abc1235"], c.Select(x => x.Id));
        Assert.Equal("src/Drain/Planner.cs", Assert.Single(c[0].Files));
    }

    [Theory]
    [InlineData("hello", "No commits found")]
    [InlineData("abc1234|2027-01-05|Ines|x", "--name-only")]
    [InlineData("abc1234|2027-02-31|Ines|x\na.cs", "does not exist")]
    [InlineData("0c96ab4|2026-12-23|agent-44|x\nweb/settings.html", "nothing newer")]
    public void A_log_that_cannot_help_says_why(string log, string why) =>
        Assert.Contains(why, Assert.Throws<BadInput>(() => GitLog.Append(Drain, log)).Message);

    [Theory]
    [InlineData("\"today\": \"2027-01-04\",", "", "today")]
    [InlineData("\"hoursPerDay\": 14", "\"hoursPerDay\": 0", "Hours a day")]
    [InlineData("\"hoursPerDay\": 14", "\"hoursPerDay\": \"many\"", "hoursPerDay")]
    [InlineData("\"opening\": \"2027-01-29\"", "\"opening\": \"2026-01-29\"", "after today")]
    [InlineData("\"commit\": \"a83d5f2\"", "\"commit\": \"nope\"", "nope")]
    [InlineData("\"basis\": \"guess\"", "\"basis\": \"sure\"", "basis")]
    [InlineData("\"lab\": \"pool\"", "\"lab\": \"moon\"", "moon")]
    [InlineData("\"today\"", "today", "near line")]
    public void Wrong_data_is_refused_with_the_place(string from, string to, string named)
    {
        Assert.Contains(from, SampleText);
        Assert.Contains(named, Assert.Throws<BadInput>(() => Intake.Workspace(SampleText.Replace(from, to))).Message);
    }

    const string Note = "Broker drill on Windows 11, build 0c96ab4, Jan 5. Cut the broker for 10 minutes. It passed: reconnected after 38 s, no failures. Test written by Tomas.";

    [Fact]
    public void The_word_rules_read_a_note()
    {
        var r = LabNote.ByRules(Drain, Note, new(2027, 1, 6));
        Assert.Equal(("A5", "0c96ab4", new DateOnly(2027, 1, 5), true, "Tomas"), (r.Criterion, r.Commit, r.On!.Value, r.Pass!.Value, r.TestBy));
        Assert.Equal(["Windows 11 multi-session"], r.Platforms);
    }

    [Theory]
    [InlineData("It failed after 40 s", false)]
    [InlineData("No sessions lost, it held", true)]
    [InlineData("Passed on one host and failed on the other", null)]
    [InlineData("We looked at it", null)]
    public void An_unclear_result_is_left_open(string note, bool? pass) => Assert.Equal(pass, LabNote.ByRules(Drain, note, new(2027, 1, 6)).Pass);

    [Fact]
    public void What_the_model_says_beyond_the_note_is_dropped()
    {
        const string answer = """
            Sure! {"criterion":"A5","platforms":["Windows 11 multi-session","Windows Server 2022"],"sessions":500,"build":"7f5a1e8","date":"2027-01-05","passed":false,"testBy":"Ines","quote":"reconnected after 38 s"}
            """;
        var (run, dropped) = LabNote.CheckAnswer(Drain, Note, new(2027, 1, 6), answer);
        Assert.Equal(["build", "date", "platform", "result", "sessions", "who wrote the test"], dropped.Append("date").Distinct().Order());
        Assert.DoesNotContain("date", dropped);
        Assert.Equal(("A5", "reconnected after 38 s"), (run.Criterion, run.Result));
        Assert.Null(run.Commit);
        Assert.Null(run.Pass);
        Assert.Null(run.Sessions);
        Assert.Null(run.TestBy);
    }

    [Fact]
    public async Task A_result_that_only_the_model_sees_is_named_for_checking()
    {
        var m = new ModelGateway("http://x", new(new Fake(() => Reply("{\"criterion\":\"A5\",\"passed\":true}"))));
        Assert.Contains("the choice of criterion and the result: check those", (await LabNote.Read(Sample, Drain, "Cut the broker. All fine.", m, null, default)).Why);
        Assert.Contains("the choice of criterion: check that one", (await LabNote.Read(Sample, Drain, "Cut the broker. It passed.", m, null, default)).Why);
    }

    sealed class Fake(Func<HttpResponseMessage> answer) : HttpMessageHandler
    {
        public string? Sent;
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage m, CancellationToken stop) { Sent = await m.Content!.ReadAsStringAsync(stop); return answer(); }
    }

    static HttpResponseMessage Reply(string text) => new(HttpStatusCode.OK) { Content = new StringContent(System.Text.Json.JsonSerializer.Serialize(new { choices = new[] { new { message = new { content = text } } } }), Encoding.UTF8) };

    [Fact]
    public async Task The_answer_says_who_read_the_note()
    {
        Task<NoteReading> Read(ModelGateway m, string note = Note) => LabNote.Read(Sample, Drain, note, m, null, default);
        Assert.Equal("rules", (await Read(new(null))).Source);
        Assert.Equal("rules", (await Read(new("http://x", new(new Fake(() => throw new HttpRequestException()))))).Source);
        Assert.Equal("rules", (await Read(new("not an address"))).Source);
        Assert.Equal("rules", (await Read(new("http://x", new(new Fake(() => Reply("I cannot")))))).Source);
        Assert.Equal("rules", (await Read(new("http://x", new(new Fake(() => new(HttpStatusCode.OK) { Content = new StringContent("[]") }))))).Source);
        var fake = new Fake(() => Reply("{\"criterion\":\"A5\"}"));
        var read = await Read(new("http://x", new(fake)), Note + " Mail ines@example.com");
        Assert.Equal("model", read.Source);
        Assert.Contains("build", read.Missing);
        Assert.DoesNotContain("ines@example.com", fake.Sent);
    }
}
