namespace CutoverDesk.Api;

public record Principal(string Subject, string AgencyId, string Role, bool Mfa, string[] ClientIds, string[]? ContractAgencyIds);

public record Decision(bool Allowed, string Reason);

public static class Policy
{
    public static readonly Dictionary<string, string[]> NewRoles = new()
    {
        ["caregiver"] = [Actions.ViewSchedule, Actions.ClockVisit],
        ["scheduler"] = [Actions.ViewSchedule, Actions.EditVisit],
        ["coordinator"] = [Actions.ViewSchedule, Actions.ClockVisit, Actions.EditVisit],
        ["agency_admin"] = [Actions.ViewSchedule, Actions.EditVisit, Actions.ExportPhi],
        ["family_delegate"] = [Actions.ViewSchedule],
        ["payer_auditor"] = [Actions.ViewSchedule, Actions.ExportPhi],
    };

    // What the old platform's own permission table grants: the baseline every move is compared against.
    public static readonly Dictionary<string, string[]> LegacyRoles = new()
    {
        ["AIDE"] = [Actions.ViewSchedule, Actions.ClockVisit],
        ["SCHED"] = [Actions.ViewSchedule, Actions.EditVisit],
        ["COORD"] = [Actions.ViewSchedule, Actions.ClockVisit, Actions.EditVisit],
        ["ADMIN"] = [Actions.ViewSchedule, Actions.EditVisit, Actions.ExportPhi],
        ["FAMILY"] = [Actions.ViewSchedule],
        ["AUDITOR"] = [Actions.ViewSchedule, Actions.ExportPhi],
    };

    static readonly HashSet<string> ClientBound = ["caregiver", "family_delegate", "AIDE", "FAMILY"];
    static readonly HashSet<string> Payers = ["payer_auditor", "AUDITOR"];

    public static Decision Decide(Principal p, string action, Client client, bool legacy)
    {
        var table = legacy ? LegacyRoles : NewRoles;
        if (!table.TryGetValue(p.Role, out var allowed))
            return new(false, p.Role == "" ? "the token carries no role" : $"role {p.Role} is unknown");
        if (!allowed.Contains(action)) return new(false, $"role {p.Role} does not include this action");

        if (Payers.Contains(p.Role))
        {
            if (p.ContractAgencyIds is not null && !p.ContractAgencyIds.Contains(client.AgencyId))
                return new(false, "the payer has no contract with this client's agency");
        }
        else if (p.AgencyId != client.AgencyId) return new(false, "the client belongs to another agency");

        if (ClientBound.Contains(p.Role) && !p.ClientIds.Contains(client.Id))
            return new(false, "this person is not assigned to this client");
        if (action == Actions.ExportPhi && !p.Mfa) return new(false, "exporting health records needs multi-factor sign-in");
        return new(true, $"role {p.Role} includes this action and every condition holds");
    }
}
