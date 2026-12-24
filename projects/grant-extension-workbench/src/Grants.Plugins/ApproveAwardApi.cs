using Microsoft.Xrm.Sdk;
using Microsoft.Xrm.Sdk.Query;

namespace Grants.Plugins;

/// <summary>
/// Main operation of the custom API grt_ApproveAward.
/// In: ApplicationId (Guid). Out: AwardId (Guid), AlreadyAwarded (bool).
/// </summary>
public sealed class ApproveAwardApi : PluginBase
{
    protected override void Run(PluginScope scope)
    {
        var id = (Guid)scope.Context.InputParameters["ApplicationId"];

        // Read as the calling user, so Dataverse security decides what they can see.
        var application = scope.User.Retrieve(Tables.Application, id, new ColumnSet(true));

        var existing = Query(scope.System, Tables.Award, "grt_applicationid", id);
        if (existing.Count > 0)
        {
            scope.Trace.Trace("award already exists: {0}", existing[0].Id);
            scope.Context.OutputParameters["AwardId"] = existing[0].Id;
            scope.Context.OutputParameters["AlreadyAwarded"] = true;
            return;
        }

        var caller = scope.System.Retrieve("systemuser", scope.Context.InitiatingUserId, new ColumnSet("grt_role"));
        if (caller.GetAttributeValue<string>("grt_role") != Roles.Manager)
            throw new InvalidPluginExecutionException("Only a Grants Manager can approve an award.");
        if (application.GetAttributeValue<EntityReference>("createdby").Id == scope.Context.InitiatingUserId)
            throw new InvalidPluginExecutionException("You entered this application, so another manager must approve it.");
        if (application.GetAttributeValue<OptionSetValue>("statuscode").Value != Status.UnderReview)
            throw new InvalidPluginExecutionException("Only an application under review can be awarded.");

        var opportunityRef = application.GetAttributeValue<EntityReference>("grt_opportunityid");

        // Writing the parent first takes its row lock, so two approvals cannot both spend the same balance.
        scope.System.Update(new Entity(Tables.Opportunity, opportunityRef.Id) { ["grt_lockedon"] = scope.Context.OperationCreatedOn });

        var opportunity = scope.System.Retrieve(Tables.Opportunity, opportunityRef.Id, new ColumnSet("grt_budget"));
        var budget = opportunity.GetAttributeValue<Money>("grt_budget").Value;
        var committed = Query(scope.System, Tables.Award, "grt_opportunityid", opportunityRef.Id)
            .Sum(a => a.GetAttributeValue<Money>("grt_amount").Value);
        var amount = application.GetAttributeValue<Money>("grt_requestedamount").Value;
        scope.Trace.Trace("budget={0} committed={1} this={2}", budget, committed, amount);
        if (committed + amount > budget)
            throw new InvalidPluginExecutionException(
                $"Award of {amount:N2} exceeds the {budget - committed:N2} left in the program budget.");

        var awardId = scope.System.Create(new Entity(Tables.Award)
        {
            ["grt_applicationid"] = new EntityReference(Tables.Application, id),
            ["grt_opportunityid"] = opportunityRef,
            ["grt_amount"] = new Money(amount),
        });
        scope.System.Update(new Entity(Tables.Application, id) { ["statuscode"] = new OptionSetValue(Status.Awarded) });

        scope.Context.OutputParameters["AwardId"] = awardId;
        scope.Context.OutputParameters["AlreadyAwarded"] = false;
    }

    private static IReadOnlyList<Entity> Query(IOrganizationService service, string table, string column, Guid value)
    {
        var query = new QueryExpression(table) { ColumnSet = new ColumnSet(true) };
        query.Criteria.AddCondition(column, ConditionOperator.Equal, value);
        return service.RetrieveMultiple(query).Entities.ToList();
    }
}
