using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.RazorPages;
using SafeRepro.Clinic;

namespace SafeRepro.Pages;

/// <summary>Everything the page shows is worked out again from the message in the form, so the server keeps nothing between two clicks.</summary>
[IgnoreAntiforgeryToken]
public class IndexModel(Agent agent) : PageModel
{
    public static readonly (string Id, string Title, string About)[] Tickets =
    [
        ("long-name", "Tube label not printed", "The night batch stopped at this patient."),
        ("spring-night", "Night result rejected", "One result from the emergency room is missing."),
        ("leap-day", "Age not worked out", "The result came in and was not filed."),
        ("name-in-result", "Text instead of a number", "The lab typed a sentence into the value."),
        ("lost-flag", "High value filed as normal", "No error. A nurse noticed it."),
    ];

    public string Ticket { get; private set; } = "";
    public string Message { get; private set; } = "";
    public string Step { get; private set; } = "start";
    public bool Signed { get; private set; }
    public string Problem { get; private set; } = "";
    public Handoff? Handoff { get; private set; }
    public Diagnosis? Diagnosis { get; private set; }
    public Outcome? FixedStandIn { get; private set; }
    public Outcome? FixedReal { get; private set; }

    public Task OnGet() => Show(Tickets[0].Id, null, "start", false);

    public Task OnPost(string? ticket, string? message, string? step, bool signed) => Show(ticket ?? "", message, step ?? "start", signed);

    private async Task Show(string ticket, string? message, string step, bool signed)
    {
        Ticket = Tickets.Any(t => t.Id == ticket) ? ticket : "";
        Message = (step == "open" && Ticket != "" ? Source.Read(Ticket + ".hl7") : message ?? (Ticket == "" ? "" : Source.Read(Ticket + ".hl7"))).ReplaceLineEndings("\n").Trim();
        if (Ticket != "" && Message != Source.Read(Ticket + ".hl7").Trim())
        {
            Ticket = "";
        }
        Signed = signed || step == "sign";
        Step = step is "keep" or "sign" ? "keep" : step is "ask" or "fix" ? step : "start";
        try
        {
            Handoff = new Handoff(Message, Signed);
        }
        catch (BadInput e)
        {
            Problem = e.Message;
            return;
        }
        if (Handoff.State != State.Ready && Step is "ask" or "fix")
        {
            Step = Handoff.State == State.Ready ? Step : "keep";
        }
        if (Handoff.State == State.NoFailure)
        {
            Step = "start";
        }
        if (Step == "ask")
        {
            Diagnosis = await agent.Ask(Handoff, HttpContext.RequestAborted);
        }
        if (Step == "fix")
        {
            FixedStandIn = Outcome.Run(Hl7.Parse(Handoff.Text), withFix: true);
            FixedReal = Outcome.Run(Hl7.Parse(Message), withFix: true);
        }
    }
}
