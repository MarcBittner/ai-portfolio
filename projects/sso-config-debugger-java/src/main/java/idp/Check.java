package idp;

import com.fasterxml.jackson.databind.JsonNode;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class Check {
    public record Finding(String area, String check, String status, String detail, String fix) {}

    public record Report(String customer, String idp, String verdict, int fail, int warn, List<Finding> findings) {}

    private final List<Finding> out = new ArrayList<>();

    private void add(String area, String check, boolean ok, String warnOrFail, String detail, String fix) {
        out.add(new Finding(area, check, ok ? "PASS" : warnOrFail, ok ? "" : detail, ok ? "" : fix));
    }

    private static String s(JsonNode n, String k) {
        JsonNode v = n.get(k);
        return v == null || v.isNull() ? "" : v.asText();
    }

    public static Report run(JsonNode c) {
        Check k = new Check();
        JsonNode oidc = c.get("oidc"), saml = c.get("saml"), scim = c.get("scim");
        if (oidc != null) k.oidc(oidc);
        if (saml != null) k.saml(saml);
        if (scim != null) k.scim(scim);
        if (oidc == null && saml == null && scim == null) throw new IllegalArgumentException("nothing to check: add an oidc, saml or scim section");
        int fail = (int) k.out.stream().filter(f -> f.status().equals("FAIL")).count();
        int warn = (int) k.out.stream().filter(f -> f.status().equals("WARN")).count();
        return new Report(s(c, "customer"), s(c, "idp"), fail > 0 ? "BROKEN" : warn > 0 ? "WORKS, RISKY" : "HEALTHY", fail, warn, k.out);
    }

    void oidc(JsonNode o) {
        String a = "OIDC";
        add(a, "Issuer matches discovery document", s(o, "issuer").equals(s(o, "discoveryIssuer")), "FAIL",
                "Token issuer '" + s(o, "issuer") + "' differs from discovery issuer '" + s(o, "discoveryIssuer") + "'. Libraries compare these exactly, so every ID token is rejected.",
                "Set the issuer to the exact discovery value, including any trailing slash.");
        boolean exact = false;
        for (JsonNode r : o.withArray("registeredRedirects")) exact |= r.asText().equals(s(o, "redirectUri"));
        add(a, "Redirect URI is an exact registered match", exact, "FAIL",
                "Redirect '" + s(o, "redirectUri") + "' is not in the registered list " + o.get("registeredRedirects") + ".",
                "Register the exact URI. Do not use wildcards: they turn the redirect into an open redirect.");
        boolean pub = s(o, "clientType").equals("public");
        add(a, "PKCE (S256) for public clients", !pub || s(o, "codeChallengeMethod").equals("S256"), "FAIL",
                "Public client sends code_challenge_method='" + s(o, "codeChallengeMethod") + "'.", "Require S256; reject plain and missing challenges.");
        add(a, "No implicit flow", !s(o, "responseTypes").contains("token"), "FAIL",
                "response_types '" + s(o, "responseTypes") + "' returns tokens in the URL fragment.", "Use authorization code with PKCE.");
        add(a, "Audience is this client", s(o, "aud").equals(s(o, "clientId")), "FAIL",
                "aud '" + s(o, "aud") + "' is not client_id '" + s(o, "clientId") + "'.", "Reject tokens whose aud does not name this client.");
        String alg = s(o, "idTokenAlg");
        add(a, "ID token signature algorithm", alg.equals("RS256") || alg.equals("ES256"), "FAIL",
                "Algorithm '" + alg + "' is not an asymmetric algorithm.", "Pin RS256 or ES256; never accept 'none' or a shared-secret algorithm on a public client.");
        add(a, "Nonce present and bound to session", o.path("nonceBound").asBoolean(), "FAIL", "No nonce check: ID tokens can be replayed.", "Send a nonce, store it in the session, compare on return.");
        int at = o.path("accessTokenTtlSec").asInt();
        add(a, "Access token lifetime", at <= 3600, "WARN", "Access tokens live " + at / 60 + " minutes.", "Keep access tokens at 60 minutes or less and rely on refresh.");
        add(a, "Refresh token rotation", o.path("refreshRotation").asBoolean(), "WARN",
                "Refresh tokens are reusable for " + o.path("refreshTtlDays").asInt() + " days with no rotation, so a stolen one works silently.",
                "Rotate on every use and revoke the family on reuse.");
        int skew = o.path("clockSkewSec").asInt();
        add(a, "Clock skew inside tolerance", Math.abs(skew) <= 120, "FAIL",
                "IdP clock is " + skew + " s off: iat is in the future or exp already passed on arrival.", "Fix NTP on the IdP or the service; allow at most 2 minutes of leeway.");
    }

    void saml(JsonNode m) {
        String a = "SAML";
        add(a, "Audience equals SP entity ID", s(m, "audience").equals(s(m, "spEntityId")), "FAIL",
                "Assertion audience '" + s(m, "audience") + "' vs SP entity ID '" + s(m, "spEntityId") + "'.", "Update the audience restriction in the IdP app to the SP entity ID.");
        add(a, "ACS URL exact match", s(m, "recipient").equals(s(m, "acsUrl")), "FAIL",
                "Recipient '" + s(m, "recipient") + "' vs ACS '" + s(m, "acsUrl") + "'.", "Copy the ACS URL from SP metadata; http versus https counts as different.");
        add(a, "Assertion is signed", m.path("assertionSigned").asBoolean() || m.path("responseSigned").asBoolean(), "FAIL",
                "Neither response nor assertion carries a signature.", "Enable signing in the IdP app and require it in the SP.");
        String sig = s(m, "signatureAlg");
        add(a, "Signature algorithm", !sig.contains("sha1"), "WARN", "Signature uses " + sig + ".", "Move to rsa-sha256.");
        Instant now = Instant.parse(s(m, "now")), end = Instant.parse(s(m, "notOnOrAfter"));
        long late = Duration.between(end, now).getSeconds();
        add(a, "Assertion not expired (with 2 min skew)", late <= 120, "FAIL",
                "NotOnOrAfter passed " + late + " s before arrival. Usually clock drift or a stale browser tab.", "Check NTP on both sides; do not widen the window past 5 minutes.");
        add(a, "InResponseTo matches a pending request", m.path("inResponseToKnown").asBoolean(), "WARN",
                "Unsolicited response accepted.", "Reject unsolicited responses unless IdP-initiated login is deliberately enabled.");
        long days = Duration.between(now, Instant.parse(s(m, "certNotAfter"))).toDays();
        add(a, "Signing certificate validity", days > 30, days < 0 ? "FAIL" : "WARN",
                days < 0 ? "Signing certificate expired " + (-days) + " days ago." : "Signing certificate expires in " + days + " days.",
                "Import the rolled certificate next to the old one, then remove the old one after the IdP switches.");
    }

    void scim(JsonNode p) {
        String a = "SCIM";
        boolean core = false;
        for (JsonNode x : p.withArray("schemas")) core |= x.asText().equals("urn:ietf:params:scim:schemas:core:2.0:User");
        add(a, "Core User schema declared", core, "FAIL", "schemas is " + p.get("schemas") + ".", "Send urn:ietf:params:scim:schemas:core:2.0:User.");
        add(a, "userName present", !s(p, "userName").isBlank(), "FAIL", "userName is missing.", "Map a stable unique attribute (usually email) to userName.");
        add(a, "active is a boolean", p.has("active") && p.get("active").isBoolean(), "FAIL",
                "active is the string '" + s(p, "active") + "'. Some IdPs send strings.", "Coerce 'True'/'False' strings to booleans at the edge.");
        int primary = 0;
        for (JsonNode e : p.withArray("emails")) if (e.path("primary").asBoolean()) primary++;
        add(a, "Exactly one primary email", primary == 1, "WARN", primary + " emails flagged primary.", "Pick the first or the work email deterministically.");
        String op = s(p, "patchOp");
        add(a, "PATCH op accepted case-insensitively", op.isEmpty() || op.equals(op.toLowerCase()), "WARN",
                "Op '" + op + "' is capitalised, as Entra ID sends it.", "Lower-case the op before dispatch.");
        add(a, "externalId kept for matching", !s(p, "externalId").isBlank(), "WARN", "No externalId: renamed users will be created twice.", "Store externalId and match on it before userName.");
    }
}
