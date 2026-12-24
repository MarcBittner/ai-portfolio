using Microsoft.Xrm.Sdk;

namespace Grants.Plugins;

/// <summary>PreOperation on Create and Update of grt_application. Rules that need the parent record.</summary>
public sealed class ApplicationRulesPlugin : PluginBase
{
    protected override void Run(PluginScope scope)
    {
        var target = (Entity)scope.Context.InputParameters["Target"];
        var current = target;
        if (scope.Context.MessageName == "Update")
        {
            current = new Entity(target.LogicalName, target.Id);
            foreach (var a in scope.Context.PreEntityImages["PreImage"].Attributes) current[a.Key] = a.Value;
            foreach (var a in target.Attributes) current[a.Key] = a.Value;
            // Awarding and submitting change only the status; they have their own checks.
            if (!target.Contains("grt_requestedamount") && !target.Contains("grt_matchamount")) return;
        }

        var opportunityRef = current.GetAttributeValue<EntityReference>("grt_opportunityid");
        var opportunity = scope.System.Retrieve(Tables.Opportunity, opportunityRef.Id,
            new Microsoft.Xrm.Sdk.Query.ColumnSet("grt_closeson", "grt_ceiling", "grt_name"));

        var closes = opportunity.GetAttributeValue<DateTime>("grt_closeson");
        if (scope.Context.OperationCreatedOn.Date > closes.Date)
            throw new InvalidPluginExecutionException(
                $"{opportunity.GetAttributeValue<string>("grt_name")} closed on {closes:yyyy-MM-dd}. The application cannot be saved.");

        var requested = current.GetAttributeValue<Money>("grt_requestedamount").Value;
        var ceiling = opportunity.GetAttributeValue<Money>("grt_ceiling").Value;
        scope.Trace.Trace("requested={0} ceiling={1}", requested, ceiling);
        if (requested > ceiling)
            throw new InvalidPluginExecutionException(
                $"Requested amount {requested:N2} is above the {ceiling:N2} award ceiling for this opportunity.");
    }
}
