namespace VictimPortal.Web.Data;

public sealed record Person(Guid Id, string Name, string Language);

public sealed class Portal
{
    private readonly OrgService _org;
    private readonly TimeProvider _clock;

    public Portal(OrgService org, TimeProvider clock)
    {
        _org = org;
        _clock = clock;
        Reset();
    }

    public IOrgService Org => _org;
    public IReadOnlyList<TraceLine> Trace => _org.RecentTrace();
    public DateOnly Today => DateOnly.FromDateTime(_clock.GetUtcNow().UtcDateTime);

    public IReadOnlyList<Person> People() => _org.RetrieveMultiple(Fetch.All("contact", "name"))
        .Select(c => new Person(c.Id, c.Text("name"), c.Text("language"))).ToList();

    public Entity CaseFor(Guid contactId) => _org.RetrieveMultiple(Fetch.Where("incident", "contactid", contactId))[0];

    public IReadOnlyList<Entity> Mine(string entity, Guid contactId) => _org.RetrieveMultiple(Fetch.Where(entity, "contactid", contactId));

    public void Reset() => _org.Atomically(Seed);

    private void Seed()
    {
        _org.Clear();
        var rivera = Add("offender", ("name", "D. Cole"), ("number", "BK-5521"), ("custodystatus", "In custody"));
        var hale = Add("offender", ("name", "R. Hale"), ("number", "BK-5874"), ("custodystatus", "In custody"));
        var maria = Add("contact", ("name", "Maria Reyes"), ("language", "en"));
        var james = Add("contact", ("name", "James Okafor"), ("language", "en"));
        var lucia = Add("contact", ("name", "Lucía Fernández"), ("language", "es"));
        Case("VS-0142", maria, rivera, "Burglary with assault", "In prosecution", -90, 12, "T. Nguyen");
        Case("VS-0157", lucia, rivera, "Stalking", "In prosecution", -60, 19, "T. Nguyen");
        Case("VS-0163", james, hale, "Aggravated assault", "Open", -30, 26, "P. Adams");
        _org.Create(new Entity("claim")
        {
            ["contactid"] = james,
            ["incidentid"] = CaseFor(james).Id,
            ["expensetype"] = "medical",
            ["amount"] = 1280.00m,
            ["expensedate"] = Today.AddDays(-28),
        });
        _org.Trace.Clear();
    }

    private void Case(string name, Guid contact, Guid offender, string offense, string status, int daysAgo, int hearingIn, string advocate) =>
        Add("incident", ("name", name), ("contactid", contact), ("offenderid", offender), ("offense", offense), ("status", status),
            ("incidentdate", Today.AddDays(daysAgo)), ("hearingdate", Today.AddDays(hearingIn)), ("advocate", advocate));

    private Guid Add(string entity, params (string Name, object Value)[] values)
    {
        var e = new Entity(entity);
        foreach (var (name, value) in values) e[name] = value;
        return _org.Create(e);
    }
}
