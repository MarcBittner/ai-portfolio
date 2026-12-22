package channel;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.servlet.mvc.method.annotation.RequestMappingHandlerMapping;

@SpringBootTest
@AutoConfigureMockMvc
class ApiTest {
    @Autowired MockMvc mvc;
    @Autowired JwtEncoder encoder;
    @Autowired RequestMappingHandlerMapping requestMappingHandlerMapping;

    private String bearer(String client) {
        return "Bearer " + Security.token(encoder, client);
    }

    @Test
    void tokenScopesAndClaimsAreEnforced() throws Exception {
        mvc.perform(get("/api/patients/p-100/timeline")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/patients/p-100/timeline").header("Authorization", "Bearer not-a-token"))
                .andExpect(status().isUnauthorized());
        mvc.perform(get("/api/patients/p-100/timeline").header("Authorization", bearer("patient-app")))
                .andExpect(status().isOk());
        mvc.perform(get("/api/patients/p-200/timeline").header("Authorization", bearer("patient-app")))
                .andExpect(status().isForbidden());
        mvc.perform(get("/api/audit").header("Authorization", bearer("patient-app")))
                .andExpect(status().isForbidden());
        mvc.perform(post("/api/feeds/hillcrest/bundle").header("Authorization", bearer("lakeside-emr"))
                        .contentType(MediaType.APPLICATION_JSON).content("{\"resourceType\":\"Bundle\",\"entry\":[]}"))
                .andExpect(status().isForbidden());
        mvc.perform(get("/api/audit").header("Authorization", bearer("care-navigator")))
                .andExpect(jsonPath("$[0].result").value("denied: token is for another health system"));
    }

    @Test
    void somethingThatIsNotABundleIsRejected() throws Exception {
        mvc.perform(post("/api/feeds/lakeside/bundle").header("Authorization", bearer("lakeside-emr"))
                        .contentType(MediaType.APPLICATION_JSON).content("{}"))
                .andExpect(status().isBadRequest());
    }

    @Test
    void everyApiRouteIsInTheOpenApiFile() throws Exception {
        String spec;
        try (var in = getClass().getResourceAsStream("/static/openapi.yaml")) {
            spec = new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
        for (var info : requestMappingHandlerMapping.getHandlerMethods().keySet()) {
            for (String path : info.getPatternValues()) {
                if (path.startsWith("/api/")) {
                    assertTrue(spec.contains("  " + path + ":"), path);
                }
            }
        }
    }
}
