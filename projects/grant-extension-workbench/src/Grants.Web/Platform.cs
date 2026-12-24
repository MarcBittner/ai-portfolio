using Grants.Plugins;
using Microsoft.Xrm.Sdk;
using Microsoft.Xrm.Sdk.Query;

namespace Grants.Web;

public sealed record Step(string Stage, string Name, string Kind, bool Ok, List<string> Trace);

public sealed record Outcome(bool Ok, string Message, Guid Correlation, List<Step> Steps);

public sealed record User(Guid Id, string Key, string Name, string Role, string Unit);

/// <summary>
/// A small in-memory stand-in for the parts of Dataverse the plug-ins touch: the event pipeline,
/// one transaction per request, business-unit read security, required fields and an alternate key.
/// </summary>
public sealed class Platform
{
    public static readonly User[] Users =
    [
        new(Guid.Parse("11111111-0000-0000-0000-000000000001"), "casey", "Casey Lin", Roles.Caseworker, "North Region"),
        new(Guid.Parse("11111111-0000-0000-0000-000000000002"), "morgan", "Morgan Reyes", Roles.Manager, "North Region"),
        new(Guid.Parse("11111111-0000-0000-0000-000000000003"), "sam", "Sam Okafor", Roles.Manager, "South Region"),
    ];

    private Dictionary<(string, Guid), Entity> rows = new();
    private readonly DateTime today;

    public bool CustomCode { get; set; } = true;

    public Platform(DateTime today) => this.today = today;

    public IEnumerable<Entity> Table(string name) => rows.Values.Where(e => e.LogicalName == name);

    public Entity Get(string table, Guid id) =>
        rows.TryGetValue((table, id), out var e) ? e : throw new InvalidPluginExecutionException("Record not found.");

    public void Seed(Entity e) => rows[(e.LogicalName, e.Id)] = e;

    public Outcome Create(User user, Entity target) =>
        Transaction(user, steps =>
        {
            target.Id = target.Id == Guid.Empty ? Guid.NewGuid() : target.Id;
            target["createdby"] = new EntityReference("systemuser", user.Id);
            target["grt_unit"] = user.Unit;
            Required(target, steps);
            AlternateKey(target, steps);
            if (CustomCode) Invoke(new ApplicationRulesPlugin(), user, "Create", 20, "PreOperation", Input(target), null, steps);
            rows[(target.LogicalName, target.Id)] = target;
            return "Saved.";
        });

    public Outcome Update(User user, Entity target) =>
        Transaction(user, steps =>
        {
            var before = Visible(user, Get(target.LogicalName, target.Id));
            var merged = Clone(before);
            foreach (var a in target.Attributes) merged[a.Key] = a.Value;
            Required(merged, steps);
            if (CustomCode) Invoke(new ApplicationRulesPlugin(), user, "Update", 20, "PreOperation", Input(target), before, steps);
            rows[(target.LogicalName, target.Id)] = merged;
            return "Saved.";
        });

    public Outcome Submit(User user, Guid id) =>
        Transaction(user, steps =>
        {
            var row = Visible(user, Get(Tables.Application, id));
            var ok = row.GetAttributeValue<OptionSetValue>("statuscode").Value == Status.Draft;
            steps.Add(new("Configuration", "Status reason transition: Draft to Under review", "configuration", ok, []));
            if (!ok) throw new InvalidPluginExecutionException("Only a draft can be submitted.");
            row["statuscode"] = new OptionSetValue(Status.UnderReview);
            return "Submitted for review.";
        });

    public Outcome ApproveAward(User user, Guid applicationId) =>
        Transaction(user, steps =>
        {
            if (!CustomCode)
            {
                // What configuration alone gives: a status button guarded by table privileges.
                var row = Visible(user, Get(Tables.Application, applicationId));
                var ok = row.GetAttributeValue<OptionSetValue>("statuscode").Value == Status.UnderReview;
                steps.Add(new("Configuration", "Status reason transition: Under review to Awarded", "configuration", ok, []));
                if (!ok) throw new InvalidPluginExecutionException("Only an application under review can be awarded.");
                row["statuscode"] = new OptionSetValue(Status.Awarded);
                var award = new Entity(Tables.Award, Guid.NewGuid())
                {
                    ["grt_applicationid"] = row.ToEntityReference(),
                    ["grt_opportunityid"] = row["grt_opportunityid"],
                    ["grt_amount"] = row["grt_requestedamount"],
                };
                Seed(award);
                return "Awarded. No custom code ran, so budget and separation of duties were not checked.";
            }

            var input = new ParameterCollection { ["ApplicationId"] = applicationId };
            var output = Invoke(new ApproveAwardApi(), user, Messages.ApproveAward, 30, "MainOperation", input, null, steps);
            return (bool)output["AlreadyAwarded"] ? "Already awarded; nothing changed." : "Awarded and four payments scheduled.";
        });

    private Outcome Transaction(User user, Func<List<Step>, string> work)
    {
        lock (this)
        {
            var snapshot = rows.ToDictionary(p => p.Key, p => Clone(p.Value));
            var steps = new List<Step>();
            var correlation = Guid.NewGuid();
            this.correlation = correlation;
            try
            {
                return new(true, work(steps), correlation, steps);
            }
            catch (InvalidPluginExecutionException e)
            {
                rows = snapshot;
                return new(false, e.Message, correlation, steps);
            }
        }
    }

    private Guid correlation;

    private void Required(Entity e, List<Step> steps)
    {
        if (e.LogicalName != Tables.Application) return;
        var name = e.GetAttributeValue<string>("grt_name");
        var tax = e.GetAttributeValue<string>("grt_taxid");
        var requested = e.GetAttributeValue<Money>("grt_requestedamount")?.Value ?? 0;
        var match = e.GetAttributeValue<Money>("grt_matchamount")?.Value ?? 0;
        var filled = !string.IsNullOrWhiteSpace(name) && !string.IsNullOrWhiteSpace(tax) && requested > 0;
        steps.Add(new("Configuration", "Required columns", "configuration", filled, []));
        if (!filled) throw new InvalidPluginExecutionException("Organization, tax ID and a requested amount above zero are required.");
        var shared = match >= requested * 0.2m;
        steps.Add(new("Configuration", "Business rule: match at least 20% of request", "configuration", shared, []));
        if (!shared) throw new InvalidPluginExecutionException($"Matching funds must be at least {requested * 0.2m:N2} (20% of the request).");
    }

    private void AlternateKey(Entity e, List<Step> steps)
    {
        if (e.LogicalName != Tables.Application) return;
        var opportunity = e.GetAttributeValue<EntityReference>("grt_opportunityid").Id;
        var clash = Table(Tables.Application).Any(o =>
            o.GetAttributeValue<EntityReference>("grt_opportunityid").Id == opportunity &&
            string.Equals(o.GetAttributeValue<string>("grt_taxid"), e.GetAttributeValue<string>("grt_taxid"), StringComparison.OrdinalIgnoreCase));
        steps.Add(new("Configuration", "Alternate key: tax ID + opportunity", "configuration", !clash, []));
        if (clash) throw new InvalidPluginExecutionException("This organization already has an application for this opportunity.");
    }

    public Entity Visible(User user, Entity row)
    {
        if (row.LogicalName == Tables.Application && row.GetAttributeValue<string>("grt_unit") != user.Unit)
            throw new InvalidPluginExecutionException($"{user.Name} has no read privilege on records in {row.GetAttributeValue<string>("grt_unit")}.");
        return row;
    }

    private static ParameterCollection Input(Entity target) => new() { ["Target"] = target };

    private ParameterCollection Invoke(IPlugin plugin, User user, string message, int stage, string stageName,
        ParameterCollection input, Entity? preImage, List<Step> steps, int depth = 1)
    {
        var context = new Context(user.Id, message, stage, depth, correlation, today) { InputParameters = input };
        if (preImage is not null) context.PreEntityImages["PreImage"] = preImage;
        var tracing = new Tracing();
        var step = new Step(stageName, plugin.GetType().Name, "code", true, tracing.Lines);
        var index = steps.Count;
        steps.Add(step);
        try
        {
            plugin.Execute(new Services(context, tracing, id => new Service(this, user, id is null, steps, depth)));
        }
        catch (InvalidPluginExecutionException)
        {
            steps[index] = step with { Ok = false };
            throw;
        }
        return context.OutputParameters;
    }

    private static Entity Clone(Entity e)
    {
        var copy = new Entity(e.LogicalName, e.Id);
        foreach (var a in e.Attributes) copy[a.Key] = a.Value;
        return copy;
    }

    private sealed class Service(Platform platform, User user, bool system, List<Step> steps, int depth) : IOrganizationService
    {
        public Entity Retrieve(string entityName, Guid id, ColumnSet columnSet)
        {
            if (entityName == "systemuser")
            {
                var u = Users.Single(x => x.Id == id);
                return new Entity(entityName, id) { ["grt_role"] = u.Role };
            }
            var row = platform.Get(entityName, id);
            return Clone(system ? row : platform.Visible(user, row));
        }

        public EntityCollection RetrieveMultiple(QueryBase query)
        {
            var q = (QueryExpression)query;
            var found = platform.Table(q.EntityName).Where(row => q.Criteria.Conditions.All(c =>
            {
                var value = row.Contains(c.AttributeName) ? row[c.AttributeName] : null;
                var actual = value is EntityReference r ? r.Id : value;
                return c.Operator == ConditionOperator.Equal && Equals(actual, c.Values[0]);
            }));
            return new EntityCollection(found.Select(Clone).ToList());
        }

        public Guid Create(Entity entity)
        {
            var row = Clone(entity);
            row.Id = Guid.NewGuid();
            platform.rows[(row.LogicalName, row.Id)] = row;
            if (row.LogicalName == Tables.Award)
                platform.Invoke(new DisbursementSchedulePlugin(), user, "Create", 40, "PostOperation", Input(row), null, steps, depth + 1);
            return row.Id;
        }

        public void Update(Entity entity)
        {
            var row = platform.Get(entity.LogicalName, entity.Id);
            foreach (var a in entity.Attributes) row[a.Key] = a.Value;
        }

        public void Delete(string entityName, Guid id) => throw new NotSupportedException();
        public OrganizationResponse Execute(OrganizationRequest request) => throw new NotSupportedException();
        public void Associate(string entityName, Guid entityId, Relationship relationship, EntityReferenceCollection relatedEntities) => throw new NotSupportedException();
        public void Disassociate(string entityName, Guid entityId, Relationship relationship, EntityReferenceCollection relatedEntities) => throw new NotSupportedException();
    }

    private sealed class Tracing : ITracingService
    {
        public List<string> Lines { get; } = [];
        public void Trace(string format, params object[] args) => Lines.Add(args.Length == 0 ? format : string.Format(format, args));
    }

    private sealed class Services(IPluginExecutionContext context, ITracingService tracing, Func<Guid?, IOrganizationService> create)
        : IServiceProvider, IOrganizationServiceFactory
    {
        public object? GetService(Type type) =>
            type == typeof(IPluginExecutionContext) ? context :
            type == typeof(ITracingService) ? tracing :
            type == typeof(IOrganizationServiceFactory) ? this : null;

        public IOrganizationService CreateOrganizationService(Guid? userId) => create(userId);
    }

    private sealed class Context(Guid user, string message, int stage, int depth, Guid correlation, DateTime today)
        : IPluginExecutionContext
    {
        public int Stage => stage;
        public IPluginExecutionContext ParentContext => null!;
        public int Mode => 0;
        public int IsolationMode => 2;
        public int Depth => depth;
        public string MessageName => message;
        public string PrimaryEntityName => "";
        public Guid? RequestId => correlation;
        public string SecondaryEntityName => "";
        public ParameterCollection InputParameters { get; init; } = new();
        public ParameterCollection OutputParameters { get; } = new();
        public ParameterCollection SharedVariables { get; } = new();
        public Guid UserId => user;
        public Guid InitiatingUserId => user;
        public Guid BusinessUnitId => Guid.Empty;
        public Guid OrganizationId => Guid.Empty;
        public string OrganizationName => "demo";
        public Guid PrimaryEntityId => Guid.Empty;
        public EntityImageCollection PreEntityImages { get; } = new();
        public EntityImageCollection PostEntityImages { get; } = new();
        public EntityReference OwningExtension => null!;
        public Guid CorrelationId => correlation;
        public bool IsExecutingOffline => false;
        public bool IsOfflinePlayback => false;
        public bool IsInTransaction => true;
        public Guid OperationId => correlation;
        public DateTime OperationCreatedOn => today;
    }
}
