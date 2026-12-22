namespace SprintPlanner;

public static class Seed
{
    const string Api = "Payment services", Screen = "Screening", Partner = "Partner integrations";

    public static readonly Person[] People =
    [
        new("priya", "Priya", Api, 10), new("marco", "Marco", Api, 9),
        new("lena", "Lena", Screen, 10), new("tomas", "Tomas", Screen, 6),
        new("aisha", "Aisha", Partner, 10), new("ken", "Ken", Partner, 8),
    ];

    public static readonly Objective[] Objectives =
    [
        new("bank", "Bank partner payments live", 15),
        new("screen", "New sanction screening model in production", 16),
        new("fx", "Foreign exchange quote web service v2", 15),
        new("erp", "Accounting platform integration certified", 16),
    ];

    public static readonly Item[] Items =
    [
        new("PAY-101", "Payment initiation API: idempotency keys", "bank", Api, 5, 1, null, null, 0, false, true, "priya"),
        new("SCR-201", "Match model v2: score names and aliases", "screen", Screen, 5, 2, null, null, 0, false, true, "lena"),
        new("PRT-301", "Partner adapter: signed webhooks for payment status", "bank", Partner, 5, 3, "PAY-101", null, 0, false, true, "aisha"),
        new("PRT-302", "Partner sandbox certification run", "bank", Partner, 3, 4, "PRT-301",
            "partner sandbox keys are not issued yet", 15, false, true, "aisha"),
        new("SCR-202", "Run model v2 beside v1 and compare alerts", "screen", Screen, 5, 5, "SCR-201", null, 0, false, true, "lena"),
        new("FX-401", "Quote service: rate lock with expiry", "fx", Api, 5, 6, null, null, 0, false, true, "priya"),
        new("SCR-203", "Data migration: alert history to new schema", "screen", Screen, 3, 7, null, null, 0, false, false, null),
        new("SCR-204", "Analyst sign-off and cut over to model v2", "screen", Screen, 3, 8, "SCR-202", null, 0, false, false, null),
        new("FX-402", "Quote service: blue/green deployment", "fx", Api, 3, 9, "FX-401", null, 0, false, false, null),
        new("PAY-102", "Payment status API for high volume", "bank", Api, 5, 10, "PAY-101", null, 0, false, false, null),
        new("ERP-501", "Invoice import from the accounting platform", "erp", Partner, 5, 11, null, null, 0, false, true, "ken"),
        new("FX-403", "Move rate history off the old database", "fx", Api, 5, 12, null, null, 0, false, false, null),
        new("ERP-502", "Reconcile paid invoices back to the platform", "erp", Partner, 5, 13, "ERP-501", null, 0, false, false, null),
        new("ERP-503", "Certification: error and retry cases", "erp", Partner, 3, 14, "ERP-502", null, 0, false, false, null),
    ];
}
