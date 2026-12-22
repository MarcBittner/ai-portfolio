using System.Security.Cryptography;

namespace CutoverDesk.Api;

public record Mismatch(string User, string LegacyRole, string Action, string Client, string Kind, string OldReason, string NewReason);

public record Parity(int Checked, List<Mismatch> Mismatches);

public record Event(DateTime At, string Agency, string What);

public record Session(string UserId, string FamilyId, bool Used);

public class Desk
{
    public readonly Issuer Legacy = new("legacy-login");
    public readonly Issuer Modern = new("new-login");

    readonly object _lock = new();
    Dictionary<string, Mapping> _mappings = Seed.Mappings();
    readonly Dictionary<string, Parity> _parity = new();
    readonly HashSet<string> _moved = [];
    readonly List<Event> _log = [];
    readonly Dictionary<string, Session> _sessions = new();
    readonly HashSet<string> _revoked = [];

    public void Reset()
    {
        lock (_lock)
        {
            _mappings = Seed.Mappings();
            _parity.Clear(); _moved.Clear(); _log.Clear(); _sessions.Clear(); _revoked.Clear();
        }
    }

    public Mapping MappingFor(string agency) { lock (_lock) return _mappings[agency]; }

    public object State()
    {
        lock (_lock)
            return new
            {
                agencies = Seed.Agencies.Select(a => new
                {
                    a.Id, a.Name, a.Kind,
                    people = Seed.Users.Count(u => u.AgencyId == a.Id),
                    signs_in_through = _moved.Contains(a.Id) ? Modern.Name : Legacy.Name,
                    status = _moved.Contains(a.Id) ? "moved"
                        : !_parity.TryGetValue(a.Id, out var p) ? "not checked"
                        : p.Mismatches.Count == 0 ? "ready" : "blocked",
                    mismatches = _parity.TryGetValue(a.Id, out var q) ? q.Mismatches.Count : (int?)null,
                    mapping = _mappings[a.Id],
                }).ToList(),
                users = Seed.Users.Select(u => new { u.Id, u.Name, u.AgencyId }),
                clients = Seed.Clients,
                actions = Actions.All,
                log = _log.AsEnumerable().Reverse().Take(30).ToList(),
            };
    }

    public string LegacyToken(User u) => Legacy.Sign(new()
    {
        ["sub"] = u.Id, ["agency_code"] = u.AgencyId, ["userType"] = u.LegacyRole, ["mfaEnrolled"] = u.Mfa,
        ["caseload"] = u.ClientIds, ["contracts"] = u.ContractAgencyIds,
    });

    public string ModernToken(User u, Mapping m)
    {
        var claims = new Dictionary<string, object>
        {
            ["sub"] = u.Id, ["tenant_id"] = u.AgencyId,
            ["role"] = m.RoleMap.GetValueOrDefault(u.LegacyRole, ""),
            ["amr"] = u.Mfa ? new[] { "pwd", "mfa" } : ["pwd"],
            ["client_ids"] = u.ClientIds,
        };
        if (m.CarryContracts) claims["contracted_agencies"] = u.ContractAgencyIds;
        return Modern.Sign(claims);
    }

    public async Task<(Principal Principal, Dictionary<string, object> Claims)?> Read(string token, bool legacy)
    {
        var jwt = await (legacy ? Legacy : Modern).Validate(token);
        if (jwt is null) return null;
        string[] List(string name) => jwt.Claims.Where(c => c.Type == name).Select(c => c.Value).ToArray();
        string One(string name) => List(name).FirstOrDefault() ?? "";
        var principal = legacy
            ? new Principal(jwt.Subject, One("agency_code"), One("userType"), One("mfaEnrolled") == "true", List("caseload"), List("contracts"))
            : new Principal(jwt.Subject, One("tenant_id"), One("role"), List("amr").Contains("mfa"), List("client_ids"),
                // A payer token without the contract claim is read the way many APIs read a missing filter: no filter.
                jwt.TryGetPayloadValue<object>("contracted_agencies", out _) ? List("contracted_agencies") : null);
        var claims = jwt.Claims.GroupBy(c => c.Type)
            .ToDictionary(g => g.Key, g => g.Count() > 1 || g.Key is "client_ids" or "caseload" or "contracts" or "contracted_agencies" or "amr"
                ? (object)g.Select(c => c.Value).ToArray() : g.First().Value);
        return (principal, claims);
    }

    public async Task<Parity> Compare(string agency, Mapping mapping)
    {
        var mismatches = new List<Mismatch>();
        var checks = 0;
        foreach (var u in Seed.Users.Where(u => u.AgencyId == agency))
        {
            var old = (await Read(LegacyToken(u), true))!.Value.Principal;
            var next = (await Read(ModernToken(u, mapping), false))!.Value.Principal;
            foreach (var (action, label) in Actions.All)
                foreach (var client in Seed.Clients)
                {
                    checks++;
                    var a = Policy.Decide(old, action, client, true);
                    var b = Policy.Decide(next, action, client, false);
                    if (a.Allowed != b.Allowed)
                        mismatches.Add(new(u.Name, u.LegacyRole, label, client.Name, b.Allowed ? "gains access" : "loses access", a.Reason, b.Reason));
                }
        }
        return new(checks, mismatches);
    }

    public async Task<Parity> RunParity(string agency)
    {
        var mapping = MappingFor(agency);
        var parity = await Compare(agency, mapping);
        lock (_lock)
        {
            if (ReferenceEquals(mapping, _mappings[agency])) _parity[agency] = parity;
            Log(agency, $"Parity check: {parity.Checked} requests compared, {parity.Mismatches.Count} different");
        }
        return parity;
    }

    public string? Apply(string agency, Mapping mapping)
    {
        lock (_lock)
        {
            if (_moved.Contains(agency)) return "move the agency back before changing its claim mapping";
            _mappings[agency] = mapping;
            _parity.Remove(agency);
            Log(agency, "Claim mapping changed; parity must be checked again");
            return null;
        }
    }

    public string? Cutover(string agency)
    {
        lock (_lock)
        {
            if (_moved.Contains(agency)) return "this agency has already moved";
            if (!_parity.TryGetValue(agency, out var p)) return "run the parity check first";
            if (p.Mismatches.Count > 0) return $"{p.Mismatches.Count} requests would be decided differently";
            _moved.Add(agency);
            Log(agency, "Moved to the new login platform");
            return null;
        }
    }

    public string? Rollback(string agency)
    {
        lock (_lock)
        {
            if (!_moved.Remove(agency)) return "this agency has not moved";
            Log(agency, "Rolled back to the old login platform");
            return null;
        }
    }

    public async Task<object> Access(User user, string action, Client client, bool useOldToken)
    {
        bool moved; Mapping mapping;
        lock (_lock) { moved = _moved.Contains(user.AgencyId); mapping = _mappings[user.AgencyId]; }
        var legacyToken = useOldToken || !moved;
        var token = legacyToken ? LegacyToken(user) : ModernToken(user, mapping);
        var read = (await Read(token, legacyToken))!.Value;
        var decision = moved && legacyToken
            ? new Decision(false, "this agency has moved, so tokens from the old platform are refused")
            : Policy.Decide(read.Principal, action, client, legacyToken);
        return new { decision.Allowed, decision.Reason, issuer = legacyToken ? Legacy.Name : Modern.Name, claims = read.Claims, token };
    }

    public object SignIn(User user)
    {
        lock (_lock)
        {
            // Public page: bound the store rather than let repeated sign-ins grow it.
            if (_sessions.Count > 500) { _sessions.Clear(); _revoked.Clear(); }
            var family = Convert.ToHexString(RandomNumberGenerator.GetBytes(4));
            Log(user.AgencyId, $"{user.Name} signed in (session {family})");
            return new { ok = true, refresh_token = NewRefresh(user.Id, family), family, message = "Signed in. The app holds refresh token number 1." };
        }
    }

    public object Refresh(string token)
    {
        lock (_lock)
        {
            if (!_sessions.TryGetValue(token, out var s)) return new { ok = false, message = "Unknown token. Sign in again." };
            var user = Seed.Users.First(u => u.Id == s.UserId);
            if (_revoked.Contains(s.FamilyId)) return new { ok = false, message = "Refused: this session was revoked. The person has to sign in again." };
            if (s.Used)
            {
                _revoked.Add(s.FamilyId);
                Log(user.AgencyId, $"Used refresh token replayed; session {s.FamilyId} revoked");
                return new { ok = false, message = "Refused: this token was already used, so a copy exists somewhere. The whole session is now revoked." };
            }
            _sessions[token] = s with { Used = true };
            return new { ok = true, refresh_token = NewRefresh(s.UserId, s.FamilyId), family = s.FamilyId, message = "Accepted. The old token is spent and a new one was issued." };
        }
    }

    string NewRefresh(string userId, string family)
    {
        var token = Convert.ToHexString(RandomNumberGenerator.GetBytes(16));
        _sessions[token] = new(userId, family, false);
        return token;
    }

    void Log(string agency, string what)
    {
        _log.Add(new(DateTime.UtcNow, Seed.Agencies.First(a => a.Id == agency).Name, what));
        if (_log.Count > 200) _log.RemoveAt(0);
    }
}
