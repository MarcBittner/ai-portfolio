namespace ReleaseGate;

public static class Samples
{
    private static Privilege P(string t, string a, string d) => new(t, a, d);

    private static readonly Role[] Roles =
    [
        new("Field Technician", [P("workorder", "Read", "BusinessUnit"), P("workorder", "Write", "User"), P("incident", "Read", "User")]),
        new("Service Manager", [P("workorder", "Read", "ParentChild"), P("workorder", "Write", "ParentChild"), P("workorder", "Delete", "Organization"),
            P("incident", "Read", "ParentChild"), P("incident", "Write", "BusinessUnit"), P("opportunity", "Read", "BusinessUnit")]),
        new("Seller", [P("opportunity", "Read", "BusinessUnit"), P("opportunity", "Write", "User"), P("quote", "Read", "User"), P("quote", "Write", "User"), P("incident", "Read", "User")]),
        new("Support Lead", [P("incident", "Read", "Organization"), P("incident", "Write", "Organization"), P("workorder", "Read", "Organization")])
    ];

    private static Table T(string name, string[] cols, string? key = null, string[]? sensitive = null, bool secured = false) =>
        new(name, cols, key, sensitive ?? [], secured);

    private static Dictionary<string, string> Env(string test, string prod) => new() { ["Test"] = test, ["Prod"] = prod };

    public static readonly Release[] All =
    [
        new("field-service", "Field Service work orders 2.4",
            "Technicians close work orders on site and parts used are posted to the ERP system.",
            "mfg", "unmanaged",
            [T("workorder", ["mfg_assetserial", "mfg_partsused"])],
            [T("account", ["name", "mfg_erpid"], "mfg_erpid")],
            [new("Post parts to ERP", "personal",
                [new("HTTP post", "https://erp-dev.example.test/api/consumption"), new("Read work order", "@triggerOutputs()?['body/mfg_partsused']")])],
            [new("ReserveParts", "workorder", "Update", "sync", true)],
            Roles,
            [new("mfg_ErpBaseUrl", Env("https://erp-test.example.test", ""))],
            [new("Parts consumption feed", "workorder")],
            [],
            [new("Work order form", "workorder", "mfg_warrantyend")]),
        new("quote-to-order", "Sales quote to ERP order 1.7",
            "Sellers win a quote in Dynamics 365 Sales and the order is created once in the ERP system.",
            "new", "managed",
            [T("quote", ["totalamount", "mfg_erpordernumber"]), T("opportunity", ["estimatedvalue"])],
            [T("account", ["name", "mfg_erpid"], "mfg_erpid")],
            [new("Create ERP order", "reference",
                [new("Choose company", "7f3c9a10-2b4d-4c8e-9f11-0a6b5d2e4c77"), new("Send order", "@parameters('mfg_ErpBaseUrl')")])],
            [new("CreateErpOrder", "quote", "Update", "sync", true)],
            Roles,
            [new("mfg_ErpBaseUrl", Env("https://erp-test.example.test", "https://erp.example.test"))],
            [new("Order status sync", "quote")],
            [],
            [new("Create ERP order flow", "account", "mfg_erpid")]),
        new("customer-service", "Customer Service cases 3.0",
            "A Copilot Studio agent answers order and warranty questions and opens cases.",
            "mfg", "managed",
            [T("incident", ["title", "mfg_warrantystatus"]), T("contact", ["emailaddress1", "mfg_creditlimit"], null, ["mfg_creditlimit"])],
            [T("account", ["name", "mfg_erpid"], "mfg_erpid")],
            [new("Notify on escalation", "reference", [new("Send mail", "@triggerOutputs()?['body/title']")])],
            [new("SetSla", "incident", "Create", "sync", false)],
            Roles,
            [new("mfg_SupportQueue", Env("support-test", "support"))],
            [],
            [new("Order help agent", ["incident", "contact"], false)],
            [new("Case form", "incident", "mfg_warrantystatus")])
    ];
}
