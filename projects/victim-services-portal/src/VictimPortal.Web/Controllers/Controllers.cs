using System.Globalization;
using Microsoft.AspNetCore.Mvc;
using VictimPortal.Web.Data;

namespace VictimPortal.Web.Controllers;

public sealed record CaseModel(IReadOnlyList<Person> People, Person Person, string Language, Entity Case, Entity Offender,
    IReadOnlyList<Entity> Claims, IReadOnlyList<Entity> Updates, DateOnly Today, string? Error, string? Sent);

public sealed record DeskModel(IReadOnlyList<Entity> Claims, IReadOnlyDictionary<Guid, string> Names, IReadOnlyList<Entity> Offenders,
    IReadOnlyList<TraceLine> Trace, string FeedXml, string? FeedResult, string Query, IReadOnlyList<Entity>? Rows, IReadOnlyList<string> Columns, string? QueryError);

public sealed class PortalController(Portal portal) : Controller
{
    public IActionResult Index(Guid? person, string? lang) => View(Model(person, lang));

    [HttpPost]
    public IActionResult Claim(Guid person, string? lang, string? expensetype, string? amount, string? expensedate)
    {
        var model = Model(person, lang);
        var claim = new Entity("claim")
        {
            ["contactid"] = model.Person.Id,
            ["incidentid"] = model.Case.Id,
            ["expensetype"] = expensetype ?? "",
            ["amount"] = decimal.TryParse(amount, NumberStyles.Number, CultureInfo.InvariantCulture, out var a) ? decimal.Round(a, 2) + 0.00m : null,
            ["expensedate"] = DateOnly.TryParseExact(expensedate, "yyyy-MM-dd", out var d) ? d : null,
        };
        string? error = null, sent = null;
        try
        {
            portal.Org.Create(claim);
            sent = Words.Get("sent", model.Language);
        }
        catch (InvalidPluginExecutionException e)
        {
            error = Words.Get("err-" + e.Message, model.Language);
        }
        return PartialView("_Activity", Model(person, lang) with { Error = error, Sent = sent });
    }

    [HttpPost]
    public IActionResult Reset()
    {
        portal.Reset();
        return RedirectToAction(nameof(Index));
    }

    private CaseModel Model(Guid? personId, string? lang)
    {
        var people = portal.People();
        // Ids change on reset, so an unknown id falls back to the first demo person.
        var person = people.FirstOrDefault(p => p.Id == personId) ?? people.First(p => p.Name == "Maria Reyes");
        var language = lang is "en" or "es" ? lang : person.Language;
        var crimeCase = portal.CaseFor(person.Id);
        return new CaseModel(people, person, language, crimeCase, portal.Org.Retrieve("offender", crimeCase.Ref("offenderid")),
            portal.Mine("claim", person.Id), portal.Mine("notification", person.Id).Reverse().ToList(), portal.Today, null, null);
    }
}

public sealed class StaffController(Portal portal) : Controller
{
    private const string SampleQuery = """
        <fetch top="10">
          <entity name="claim">
            <attribute name="name" />
            <attribute name="expensetype" />
            <attribute name="amount" />
            <attribute name="status" />
            <filter>
              <condition attribute="status" operator="ne" value="Denied" />
            </filter>
            <order attribute="name" />
          </entity>
        </fetch>
        """;

    public IActionResult Index() => View(Model());

    [HttpPost]
    public IActionResult Advance(Guid id, string to)
    {
        try
        {
            portal.Org.Update(new Entity("claim", id) { ["status"] = to });
        }
        catch (Exception e) when (e is InvalidPluginExecutionException or KeyNotFoundException)
        {
            return View("Index", Model(feedResult: "That claim changed. The list is up to date now."));
        }
        return RedirectToAction(nameof(Index));
    }

    [HttpPost]
    public IActionResult Feed(string? xml)
    {
        string result;
        try
        {
            result = CustodyFeed.Apply(portal.Org, xml ?? "");
        }
        catch (FormatException e)
        {
            result = "Rejected. " + e.Message;
        }
        return View("Index", Model(feedXml: xml, feedResult: result));
    }

    [HttpPost]
    public IActionResult Query(string? fetch)
    {
        try
        {
            var parsed = FetchXml.Parse(fetch ?? "");
            var rows = portal.Org.RetrieveMultiple(fetch!);
            var columns = parsed.Columns.Count > 0 ? parsed.Columns : rows.SelectMany(r => r.Attributes.Keys).Distinct().ToList();
            return View("Index", Model(query: fetch, rows: rows, columns: columns));
        }
        catch (FormatException e)
        {
            return View("Index", Model(query: fetch, queryError: e.Message));
        }
    }

    private DeskModel Model(string? feedXml = null, string? feedResult = null, string? query = null,
        IReadOnlyList<Entity>? rows = null, IReadOnlyList<string>? columns = null, string? queryError = null) =>
        new(portal.Org.RetrieveMultiple(Fetch.All("claim", "name")), portal.People().ToDictionary(p => p.Id, p => p.Name),
            portal.Org.RetrieveMultiple(Fetch.All("offender", "number")), portal.Trace, feedXml ?? CustodyFeed.Sample, feedResult,
            query ?? SampleQuery, rows, columns ?? [], queryError);
}
