using System.Text.Json.Nodes;

namespace FlowDesk;

public sealed record SupportCase(
    string Id, string Customer, string Kind, string Flow, string Reported, int HoursOpen,
    Tenant Environment, JsonObject Definition, FailedRun[] Runs,
    Action<JsonObject> EditFlow, Action<Tenant> EditEnvironment, string[] EnvironmentChanges)
{
    public (JsonObject Definition, Tenant Environment) Fixed()
    {
        var definition = (JsonObject)Definition.DeepClone();
        var environment = Environment.Copy();
        EditFlow(definition);
        EditEnvironment(environment);
        return (definition, environment);
    }
}

/// <summary>Invented customers, flows and runs.</summary>
public static class Cases
{
    public static readonly SupportCase[] All = [Invoice(), Grant(), Agent(), Vendor(), Visit()];

    public static SupportCase? Find(string id) => All.FirstOrDefault(c => c.Id == id);

    private static JsonObject Flow(string json) => JsonNode.Parse(json)!.AsObject();

    private static string Field(string name) => $"@{{triggerBody()?['{name}']}}";

    private static JsonObject Action(string connection, string operation, Dictionary<string, string> parameters, params (string After, string Status)[] runAfter) => new()
    {
        ["type"] = "OpenApiConnection",
        ["runAfter"] = new JsonObject(runAfter.Select(r => KeyValuePair.Create(r.After, (JsonNode?)new JsonArray(r.Status)))),
        ["inputs"] = new JsonObject
        {
            ["host"] = new JsonObject { ["connectionName"] = connection, ["operationId"] = operation },
            ["parameters"] = new JsonObject(parameters.Select(p => KeyValuePair.Create(p.Key, (JsonNode?)JsonValue.Create(p.Value)))),
        },
    };

    private static JsonObject Definition(string trigger, string kind, params (string Name, JsonObject Action)[] actions) => new()
    {
        ["triggers"] = new JsonObject { [trigger] = new JsonObject { ["type"] = "Request", ["kind"] = kind } },
        ["actions"] = new JsonObject(actions.Select(a => KeyValuePair.Create(a.Name, (JsonNode?)a.Action))),
    };

    private static FailedRun Run(string id, string when, string[] created, params (string, string)[] trigger) =>
        new(id, when, trigger.ToDictionary(t => t.Item1, t => t.Item2), created);

    private static SupportCase Invoice()
    {
        var env = new Tenant
        {
            Name = "Harbor Dental Group (Production)",
            Connections = new() { ["dataverse"] = new("svc-flows@harbor"), ["accounting"] = new("svc-flows@harbor"), ["teams"] = new("svc-flows@harbor") },
            RolePrivileges = ["prvCreatehd_invoice"],
            ThrottledAttempts = 3,
        };
        var flow = Definition("When_an_invoice_is_approved", "PowerApp",
            ("Record_invoice", Action("dataverse", "CreateRecord", new() { ["entityName"] = "hd_invoice", ["item/hd_number"] = Field("InvoiceNumber") })),
            ("Send_to_accounting", Action("accounting", "PostInvoice", new() { ["invoiceNumber"] = Field("InvoiceNumber") }, ("Record_invoice", "Succeeded"))),
            ("Tell_the_approver", Action("teams", "PostMessage", new() { ["message"] = "Sent to accounting" }, ("Send_to_accounting", "Succeeded"))));
        return new("invoice", "Harbor Dental Group", "Cloud flow and REST connector", "Approved invoice to accounting",
            "Approved invoices are not reaching accounting since the month end batch.", 19, env, flow,
            [
                Run("08584-771", "Tue 17:02", ["Record_invoice"], ("InvoiceNumber", "INV-4411")),
                Run("08584-772", "Tue 17:02", ["Record_invoice"], ("InvoiceNumber", "INV-4412")),
                Run("08584-779", "Tue 17:05", ["Record_invoice"], ("InvoiceNumber", "INV-4420")),
            ],
            d =>
            {
                d["actions"]!["Send_to_accounting"]!["inputs"]!["retryPolicy"] =
                    new JsonObject { ["type"] = "exponential", ["count"] = 4, ["interval"] = "PT20S" };
                d["actions"]!["Record_invoice"]!["inputs"]!["host"]!["operationId"] = "UpsertRecord";
            },
            _ => { }, []);
    }

    private static SupportCase Grant()
    {
        var env = new Tenant
        {
            Name = "Elm County Library (Production)",
            Connections = new() { ["sharepoint"] = new("j.okafor@elm (left the organisation)", Expired: true), ["outlook"] = new("svc-flows@elm") },
            ListColumns = new() { ["Grant requests"] = ["Title", "Amount"] },
        };
        var flow = Definition("When_a_request_form_is_submitted", "PowerApp",
            ("File_the_request", Action("sharepoint", "PostItem", new() { ["table"] = "Grant requests", ["item/Title"] = Field("Title"), ["item/Amount"] = Field("Amount") })),
            ("Acknowledge", Action("outlook", "SendEmailV2", new() { ["emailMessage/To"] = Field("Email") }, ("File_the_request", "Succeeded"))));
        return new("grant", "Elm County Library", "Cloud flow and SharePoint Online", "Grant request intake",
            "Staff submit the form and nothing appears in the SharePoint list.", 7, env, flow,
            [
                Run("08584-690", "Wed 08:14", [], ("Title", "Summer reading kits"), ("Amount", "1800"), ("Email", "branch2@elm.example")),
                Run("08584-702", "Wed 09:40", [], ("Title", "Large print shelf"), ("Amount", "950"), ("Email", "branch4@elm.example")),
            ],
            _ => { },
            e => e.Connections["sharepoint"] = new("svc-flows@elm"),
            ["Point the SharePoint connection reference at the service account svc-flows@elm instead of a personal sign in."]);
    }

    private static SupportCase Agent()
    {
        var env = new Tenant
        {
            Name = "Brightwater Homes (Production)",
            Connections = new() { ["orders"] = new("svc-agent@brightwater") },
            Orders = ["BW-10021", "BW-10057"],
        };
        var reply = new JsonObject
        {
            ["type"] = "Response",
            ["kind"] = "Skills",
            ["runAfter"] = new JsonObject { ["Look_up_order"] = new JsonArray("Succeeded") },
            ["inputs"] = new JsonObject { ["body"] = $"Order {Field("OrderNumber")} is scheduled." },
        };
        var flow = Definition("When_an_agent_calls_the_flow", "Skills",
            ("Look_up_order", Action("orders", "GetOrder", new() { ["orderNumber"] = Field("OrderNumber") })),
            ("Reply_to_agent", reply));
        return new("agent", "Brightwater Homes", "Copilot Studio agent action", "Order status for the customer agent",
            "The Copilot agent answers \"Something went wrong\" when a customer mistypes an order number.", 26, env, flow,
            [
                Run("08584-512", "Mon 11:20", [], ("OrderNumber", "BW-1057")),
                Run("08584-540", "Mon 15:48", [], ("OrderNumber", "10021")),
            ],
            d =>
            {
                var missing = (JsonObject)d["actions"]!["Reply_to_agent"]!.DeepClone();
                missing["runAfter"] = new JsonObject { ["Look_up_order"] = new JsonArray("Failed") };
                missing["inputs"]!["body"] = $"I could not find order {Field("OrderNumber")}. Order numbers look like BW-10021.";
                d["actions"]!["Reply_order_not_found"] = missing;
            },
            _ => { }, []);
    }

    private static SupportCase Vendor()
    {
        var env = new Tenant
        {
            Name = "Northfield Supply (Production)",
            Connections = new() { ["sharepoint"] = new("svc-flows@northfield") },
            ListColumns = new() { ["Vendors"] = ["Title", "TaxRegistrationNo"] },
        };
        var flow = Definition("When_a_vendor_form_is_submitted", "PowerApp",
            ("Add_to_vendor_list", Action("sharepoint", "PostItem", new() { ["table"] = "Vendors", ["item/Title"] = Field("Name"), ["item/VendorTaxID"] = Field("TaxId") })));
        return new("vendor", "Northfield Supply", "Cloud flow and SharePoint Online", "New vendor onboarding",
            "Every new vendor submission has failed since someone tidied up the list.", 4, env, flow,
            [
                Run("08584-655", "Wed 10:05", [], ("Name", "Kestrel Packaging"), ("TaxId", "83-1100421")),
                Run("08584-661", "Wed 11:31", [], ("Name", "Oriole Freight"), ("TaxId", "47-9002215")),
            ],
            d =>
            {
                var parameters = d["actions"]!["Add_to_vendor_list"]!["inputs"]!["parameters"]!.AsObject();
                var value = parameters["item/VendorTaxID"]!.DeepClone();
                parameters.Remove("item/VendorTaxID");
                parameters["item/TaxRegistrationNo"] = value;
            },
            _ => { }, []);
    }

    private static SupportCase Visit()
    {
        var env = new Tenant
        {
            Name = "Cobalt Field Services (Production)",
            Connections = new() { ["dataverse"] = new("svc-mobile@cobalt") },
            RolePrivileges = ["prvReadcf_sitevisit"],
        };
        var flow = Definition("When_a_visit_is_closed_in_the_app", "PowerApp",
            ("Log_the_visit", Action("dataverse", "CreateRecord", new() { ["entityName"] = "cf_sitevisit", ["item/cf_site"] = Field("Site") })));
        return new("visit", "Cobalt Field Services", "Model-driven app and Dataverse", "Close a site visit",
            "Technicians get an error when they close a visit, starting after the security role review.", 2, env, flow,
            [Run("08584-803", "Wed 13:12", [], ("Site", "Pump station 7"))],
            _ => { },
            e => e.RolePrivileges.Add("prvCreatecf_sitevisit"),
            ["Add Create on the Site Visit table (business unit level) to the Field Technician security role."]);
    }
}
