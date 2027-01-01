package claims.common;

import com.nimbusds.jose.JOSEObjectType;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import com.nimbusds.jose.proc.BadJOSEException;
import com.nimbusds.jose.proc.DefaultJOSEObjectTypeVerifier;
import com.nimbusds.jose.proc.JWSVerificationKeySelector;
import com.nimbusds.jose.proc.SecurityContext;
import com.nimbusds.jose.JOSEException;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.proc.DefaultJWTClaimsVerifier;
import com.nimbusds.jwt.proc.DefaultJWTProcessor;
import java.math.BigDecimal;
import java.text.ParseException;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.function.Predicate;

/** Sign-in and permission from a signed access token (RFC 9068). */
public class Security {
    private final Map<String, Object> config;
    private final Limits limits;
    private final DefaultJWTProcessor<SecurityContext> verifier = new DefaultJWTProcessor<>();

    public Security(Map<String, Object> config, Limits limits) {
        this.config = config;
        this.limits = limits;
        try {
            JWKSet keys = JWKSet.parse((String) config.get("token.jwks"));
            verifier.setJWSTypeVerifier(new DefaultJOSEObjectTypeVerifier<>(new JOSEObjectType("at+jwt")));
            verifier.setJWSKeySelector(new JWSVerificationKeySelector<>(JWSAlgorithm.RS256, new ImmutableJWKSet<>(keys)));
            verifier.setJWTClaimsSetVerifier(new DefaultJWTClaimsVerifier<>(
                    (String) config.get("token.audience"),
                    new JWTClaimsSet.Builder().issuer((String) config.get("token.issuer")).build(),
                    Set.of("sub", "exp", "iat")));
        } catch (ParseException e) {
            throw new IllegalStateException("bad key set", e);
        }
    }

    @SuppressWarnings("unchecked")
    public Principal signIn(String authorization) throws Refused {
        if (authorization == null || !authorization.startsWith("Bearer ")) {
            throw new Refused(401, "sign-in refused");
        }
        try {
            JWTClaimsSet token = verifier.process(authorization.substring(7), null);
            // A token stays valid until it expires, so ask the issuer whether the account still exists.
            if (!((Predicate<String>) config.get("token.active")).test(token.getSubject())) {
                throw new Refused(401, "sign-in refused");
            }
            List<String> groups = token.getStringListClaim("groups");
            return new Principal(token.getSubject(), groups == null ? Set.of() : new HashSet<>(groups));
        } catch (ParseException | BadJOSEException | JOSEException e) {
            throw new Refused(401, "sign-in refused");
        }
    }

    public void requireAny(Principal who, String... groups) throws Refused {
        for (String group : groups) {
            if (who.groups().contains(group)) {
                return;
            }
        }
        throw new Refused(403, "not allowed");
    }

    public BigDecimal paymentLimit(Principal who) {
        return limits.highest(who.groups());
    }

    /** The nightly job asks the issuer for its own token (client credentials). */
    @SuppressWarnings("unchecked")
    public String jobCredential() {
        Function<String, String> clientToken = (Function<String, String>) config.get("token.client");
        return "Bearer " + clientToken.apply((String) config.get("ldap.job.account"));
    }
}
