package idp;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiTest {
    @Autowired MockMvc mvc;
    final ObjectMapper json = new ObjectMapper();

    JsonNode sample(int i) throws Exception {
        return json.readTree(mvc.perform(get("/api/sample")).andReturn().getResponse().getContentAsString()).get(i);
    }

    @Test
    void healthy() throws Exception {
        mvc.perform(get("/health")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("ok"));
        Check.Report r = Check.run(sample(2));
        assertEquals("HEALTHY", r.verdict());
    }

    @Test
    void oktaOidcIsBrokenForNamedReasons() throws Exception {
        Check.Report r = Check.run(sample(0));
        assertEquals("BROKEN", r.verdict());
        assertTrue(r.findings().stream().anyMatch(f -> f.check().startsWith("Issuer") && f.status().equals("FAIL") && f.fix().contains("trailing")));
        assertTrue(r.findings().stream().anyMatch(f -> f.check().startsWith("Redirect") && f.status().equals("FAIL")));
        assertTrue(r.findings().stream().anyMatch(f -> f.check().startsWith("PKCE") && f.status().equals("FAIL")));
    }

    @Test
    void entraSamlAndScim() throws Exception {
        Check.Report r = Check.run(sample(1));
        assertEquals(2, r.findings().stream().filter(f -> f.status().equals("FAIL") && f.area().equals("SAML")).count());
        assertTrue(r.findings().stream().anyMatch(f -> f.check().startsWith("active") && f.status().equals("FAIL")));
        assertTrue(r.findings().stream().anyMatch(f -> f.check().startsWith("Signing certificate") && f.status().equals("WARN")));
    }

    @Test
    void diagnoseEndpointAndBadInput() throws Exception {
        mvc.perform(post("/api/diagnose").contentType(MediaType.APPLICATION_JSON).content(sample(0).toString()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.verdict").value("BROKEN"));
        mvc.perform(post("/api/diagnose").contentType(MediaType.APPLICATION_JSON).content("{}"))
                .andExpect(status().isBadRequest()).andExpect(jsonPath("$.error").exists());
    }
}
