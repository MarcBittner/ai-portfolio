package channel;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.NoSuchAlgorithmException;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.JwtClaimValidator;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.AccessDeniedHandlerImpl;

/** Stands in for an OIDC provider: the API validates these tokens exactly as it would a real issuer's. */
@Configuration
public class Security {
    static final String ISSUER = "https://demo-issuer.invalid";
    static final String AUDIENCE = "patient-channel-api";

    record Client(String scope, Map<String, String> claims) {}

    static final Map<String, Client> CLIENTS = Map.of(
            "patient-app", new Client("patient.read patient.write", Map.of("patient", "p-100")),
            "lakeside-emr", new Client("feed.write", Map.of("source", "lakeside")),
            "hillcrest-emr", new Client("feed.write", Map.of("source", "hillcrest")),
            "care-navigator", new Client("identity.link audit.read", Map.of()));

    private final KeyPair keys = generate();

    private static KeyPair generate() {
        try {
            KeyPairGenerator g = KeyPairGenerator.getInstance("RSA");
            g.initialize(2048);
            return g.generateKeyPair();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    @Bean
    JwtEncoder jwtEncoder() {
        RSAKey key = new RSAKey.Builder((RSAPublicKey) keys.getPublic())
                .privateKey((RSAPrivateKey) keys.getPrivate()).build();
        return new NimbusJwtEncoder(new ImmutableJWKSet<>(new JWKSet(key)));
    }

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder d = NimbusJwtDecoder.withPublicKey((RSAPublicKey) keys.getPublic()).build();
        d.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                new JwtClaimValidator<List<String>>("aud", a -> a != null && a.contains(AUDIENCE))));
        return d;
    }

    static String token(JwtEncoder encoder, String clientId) {
        Client c = CLIENTS.get(clientId);
        Instant now = Instant.now();
        JwtClaimsSet.Builder b = JwtClaimsSet.builder().issuer(ISSUER).audience(List.of(AUDIENCE))
                .subject(clientId).issuedAt(now).expiresAt(now.plusSeconds(600)).claim("scope", c.scope());
        c.claims().forEach(b::claim);
        return encoder.encode(JwtEncoderParameters.from(b.build())).getTokenValue();
    }

    @Bean
    SecurityFilterChain chain(HttpSecurity http, Hub hub) throws Exception {
        AccessDeniedHandlerImpl forbidden = new AccessDeniedHandlerImpl();
        return http
                .csrf(c -> c.disable())
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(a -> a
                        .requestMatchers("/api/feeds/**").hasAuthority("SCOPE_feed.write")
                        .requestMatchers("/api/patients/*/appointments/**").hasAuthority("SCOPE_patient.write")
                        .requestMatchers("/api/patients/**").hasAuthority("SCOPE_patient.read")
                        .requestMatchers("/api/identity/**").hasAuthority("SCOPE_identity.link")
                        .requestMatchers("/api/audit").hasAuthority("SCOPE_audit.read")
                        .requestMatchers("/api/**").denyAll()
                        .anyRequest().permitAll())
                .oauth2ResourceServer(o -> o.jwt(j -> {}).accessDeniedHandler((req, res, ex) -> {
                    String actor = req.getUserPrincipal() == null ? "anonymous" : req.getUserPrincipal().getName();
                    hub.record(actor, req.getMethod() + " " + req.getRequestURI(), "denied: missing scope");
                    forbidden.handle(req, res, ex);
                }))
                .build();
    }
}
