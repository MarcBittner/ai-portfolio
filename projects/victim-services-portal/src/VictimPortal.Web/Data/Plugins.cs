using System.Globalization;
using System.Security;

namespace VictimPortal.Web.Data;

public static class Fetch
{
    public static string Where(string entity, string attribute, object value, string? orderBy = null) =>
        $"<fetch><entity name=\"{entity}\"><filter><condition attribute=\"{attribute}\" operator=\"eq\" value=\"{SecurityElement.Escape(value.ToString())}\"/></filter>" +
        (orderBy is null ? "" : $"<order attribute=\"{orderBy}\"/>") + "</entity></fetch>";

    public static string All(string entity, string orderBy) =>
        $"<fetch><entity name=\"{entity}\"><order attribute=\"{orderBy}\"/></entity></fetch>";
}

public sealed class ClaimValidationPlugin(TimeProvider clock) : IPlugin
{
    public string Entity => "claim";
    public string Message => "Create";
    public Stage Stage => Stage.PreValidation;

    public void Execute(PluginContext context)
    {
        var claim = context.Target;
        var crimeCase = context.Service.Retrieve("incident", claim.Ref("incidentid"));
        if (crimeCase.Ref("contactid") != claim.Ref("contactid")) throw new InvalidPluginExecutionException("not-your-case");
        if (!ContentTypes.Claim.Field("expensetype").Options.Any(o => o.Value == claim.Text("expensetype")))
            throw new InvalidPluginExecutionException("expense-type");
        if (claim["amount"] is not decimal amount || amount <= 0 || amount > 25000) throw new InvalidPluginExecutionException("amount");
        var today = DateOnly.FromDateTime(clock.GetUtcNow().UtcDateTime);
        if (claim["expensedate"] is not DateOnly spent || spent > today || crimeCase["incidentdate"] is DateOnly happened && spent < happened)
            throw new InvalidPluginExecutionException("date");
    }
}

public sealed class ClaimNumberPlugin : IPlugin
{
    public string Entity => "claim";
    public string Message => "Create";
    public Stage Stage => Stage.PreOperation;

    public void Execute(PluginContext context)
    {
        var existing = context.Service.RetrieveMultiple(Fetch.All("claim", "name"));
        var last = existing.Select(c => int.Parse(c.Text("name")[3..], CultureInfo.InvariantCulture)).DefaultIfEmpty(1040).Max();
        context.Target["name"] = "VC-" + (last + 1).ToString(CultureInfo.InvariantCulture);
        context.Target["status"] = "Received";
    }
}

public sealed class ClaimTaskPlugin : IPlugin
{
    public string Entity => "claim";
    public string Message => "Create";
    public Stage Stage => Stage.PostOperation;

    public void Execute(PluginContext context)
    {
        var claim = context.Target;
        Notices.Send(context.Service, claim.Ref("contactid"), "claim-received", claim.Text("name"));
    }
}

public sealed class ClaimWorkflowPlugin : IPlugin
{
    public static readonly IReadOnlyDictionary<string, string[]> Next = new Dictionary<string, string[]>
    {
        ["Received"] = ["In review"],
        ["In review"] = ["Approved", "Denied"],
    };

    public string Entity => "claim";
    public string Message => "Update";
    public Stage Stage => Stage.PreValidation;

    public void Execute(PluginContext context)
    {
        var from = context.PreImage!.Text("status");
        if (!Next.GetValueOrDefault(from, []).Contains(context.Target.Text("status")))
            throw new InvalidPluginExecutionException("transition");
    }
}

public sealed class ClaimStatusNoticePlugin : IPlugin
{
    public string Entity => "claim";
    public string Message => "Update";
    public Stage Stage => Stage.PostOperation;

    public void Execute(PluginContext context)
    {
        var claim = context.PreImage!;
        Notices.Send(context.Service, claim.Ref("contactid"), "claim-" + context.Target.Text("status"), claim.Text("name"));
    }
}

public sealed class CustodyNoticePlugin : IPlugin
{
    public string Entity => "offender";
    public string Message => "Update";
    public Stage Stage => Stage.PostOperation;

    public void Execute(PluginContext context)
    {
        var status = context.Target.Text("custodystatus");
        if (status.Length == 0 || status == context.PreImage!.Text("custodystatus")) return;
        foreach (var crimeCase in context.Service.RetrieveMultiple(Fetch.Where("incident", "offenderid", context.Target.Id)))
            Notices.Send(context.Service, crimeCase.Ref("contactid"), "custody-" + status, context.PreImage.Text("name"));
    }
}

public static class Notices
{
    public static void Send(IOrgService service, Guid contactId, string template, string subject)
    {
        var language = service.Retrieve("contact", contactId).Text("language");
        var note = new Entity("notification");
        note["contactid"] = contactId;
        note["template"] = template;
        note["subject"] = subject;
        note["sentlanguage"] = language;
        service.Create(note);
    }
}
