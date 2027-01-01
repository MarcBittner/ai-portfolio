package app.compare;

import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.PlainJWT;
import com.nimbusds.jwt.SignedJWT;
import com.unboundid.ldap.sdk.LDAPException;
import com.unboundid.ldap.sdk.LDAPInterface;
import com.unboundid.ldap.sdk.SearchResultEntry;
import com.unboundid.ldap.sdk.SearchScope;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** A small token issuer inside the program. It stands in for Okta; no Okta account is used. */
final class Issuer {
    static final String NAME = "https://issuer.claims.example";
    static final String AUDIENCE = "api://claims";

    /** The three ways to write directory groups into a token that the page offers. */
    static final Set<String> MAPPINGS = Set.of("listed", "reached", "merged");

    private final RSAKey key;
    private final LDAPInterface directory;
    private final String mapping;
    private final Set<String> removed = new HashSet<>();

    Issuer(RSAKey key, LDAPInterface directory, String mapping) {
        if (!MAPPINGS.contains(mapping)) {
            throw new IllegalArgumentException("unknown mapping");
        }
        this.key = key;
        this.directory = directory;
        this.mapping = mapping;
    }

    static RSAKey newKey() {
        try {
            return new RSAKeyGenerator(2048).keyID("claims-1").generate();
        } catch (JOSEException e) {
            throw new IllegalStateException(e);
        }
    }

    String keySet() {
        return new JWKSet(key.toPublicJWK()).toString();
    }

    void remove(String uid) {
        removed.add(uid);
    }

    boolean isActive(String uid) {
        return !removed.contains(uid);
    }

    /** Every group the account is in, with the group it was reached through (null when listed). */
    Map<String, String> membership(String uid) throws LDAPException {
        Map<String, String> found = new LinkedHashMap<>();
        List<String[]> next = new ArrayList<>();
        next.add(new String[] {"uid=" + uid + ",ou=people,dc=claims,dc=example", null});
        for (int i = 0; i < next.size(); i++) {
            var hits = directory.search("ou=groups,dc=claims,dc=example", SearchScope.SUB,
                    com.unboundid.ldap.sdk.Filter.createEqualityFilter("member", next.get(i)[0]));
            for (SearchResultEntry hit : hits.getSearchEntries()) {
                String name = hit.getAttributeValue("cn");
                if (!found.containsKey(name)) {
                    found.put(name, next.get(i)[1]);
                    next.add(new String[] {hit.getDN(), name});
                }
            }
        }
        return found;
    }

    List<String> tokenGroups(String uid) throws LDAPException {
        List<String> groups = new ArrayList<>();
        membership(uid).forEach((group, via) -> {
            if (via == null || !mapping.equals("listed")) {
                groups.add(mapping.equals("merged") && group.equals("Payment-Approvers-10K") ? "Payment-Approvers-50K" : group);
            }
        });
        return groups.stream().distinct().toList();
    }

    String token(String uid) {
        return sign(claims(uid, NAME, AUDIENCE, Instant.now().plusSeconds(600)), "at+jwt", key);
    }

    JWTClaimsSet claims(String uid, String issuer, String audience, Instant expires) {
        try {
            return new JWTClaimsSet.Builder().issuer(issuer).audience(audience).subject(uid)
                    .issueTime(Date.from(expires.minusSeconds(600))).expirationTime(Date.from(expires))
                    .claim("client_id", "claims-web").jwtID(java.util.UUID.randomUUID().toString())
                    .claim("groups", tokenGroups(uid)).build();
        } catch (LDAPException e) {
            throw new IllegalStateException(e);
        }
    }

    String sign(JWTClaimsSet claims, String type, RSAKey with) {
        try {
            SignedJWT jwt = new SignedJWT(new JWSHeader.Builder(JWSAlgorithm.RS256).type(new JOSEObjectType(type))
                    .keyID(with.getKeyID()).build(), claims);
            jwt.sign(new RSASSASigner(with));
            return jwt.serialize();
        } catch (JOSEException e) {
            throw new IllegalStateException(e);
        }
    }

    RSAKey key() {
        return key;
    }

    static String unsigned(JWTClaimsSet claims) {
        return new PlainJWT(claims).serialize();
    }
}
