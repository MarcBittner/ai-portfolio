namespace Grants.Web;

public sealed record Requirement(string Id, string Need, string Built, string Why);

public static class FitGap
{
    public static readonly Requirement[] All =
    [
        new("R1", "Organization, tax ID and amount are mandatory", "Configuration: required columns", "Standard column setting."),
        new("R2", "Matching funds at least 20% of the request", "Configuration: business rule", "Both numbers are on the same record."),
        new("R3", "One application per organization per opportunity", "Configuration: alternate key", "The platform enforces uniqueness, including under concurrent saves."),
        new("R4", "Staff read only their region's applications", "Configuration: security roles and business units", "Standard row-level security."),
        new("R5", "Email the applicant when an award is made", "Configuration: Power Automate flow (not run in this demo)", "No custom logic is needed, only a trigger and a template."),
        new("R6", "No saves after the opportunity closes or above its ceiling", "Code: ApplicationRulesPlugin", "A business rule cannot read the parent opportunity, and an import or API call skips the form."),
        new("R7", "Awards never exceed the program budget", "Code: custom API grt_ApproveAward", "A rollup column is recalculated on a schedule, so it cannot stop an award inside the transaction."),
        new("R8", "The person who entered an application cannot approve it", "Code: custom API grt_ApproveAward", "Security roles grant the action on a table, not per record author."),
        new("R9", "Quarterly payments that add up to the award", "Code: DisbursementSchedulePlugin", "Rounding must be exact and happen in the same transaction as the award."),
    ];
}
