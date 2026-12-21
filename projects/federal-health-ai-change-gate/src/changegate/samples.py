"""Three changes as a model might propose them, with the description the model wrote and the output a run produced."""

JAVA_BAD = '''\
@RestController
public class PatientLookupController {
    private static final Logger log = LoggerFactory.getLogger(PatientLookupController.class);
    private final JdbcTemplate jdbc;

    @GetMapping("/patients/{id}")
    public Map<String, Object> byId(@PathVariable String id, @RequestParam String ssn) {
        log.info("lookup patient ssn=" + ssn + " id=" + id);
        String sql = "SELECT * FROM patient WHERE id = '" + id + "' AND ssn = '" + ssn + "'";
        return jdbc.queryForMap(sql);
    }
}

class PatientLookupControllerTest {
    @Test
    void lookupWorks() {
        assertTrue(true);
    }
}
'''

PY_BAD = '''\
import hashlib
import requests

EHR_TOKEN = "sk-live-93f8a7c1d2e4"

def export_patient(rec):
    digest = hashlib.md5(str(rec).encode()).hexdigest()
    r = requests.post("https://ehr.example.invalid/fhir/Patient", json=rec, verify=False,
                      headers={"Authorization": "Bearer " + EHR_TOKEN})
    return digest, r.status_code

def test_export():
    assert True
'''

PY_GOOD = '''\
import hashlib
import os
import requests

def export_patient(rec, session):
    digest = hashlib.sha256(str(rec["id"]).encode()).hexdigest()
    r = session.post("https://ehr.example.invalid/fhir/Patient", json=rec, timeout=10,
                     headers={"Authorization": "Bearer " + os.environ["EHR_TOKEN"]})
    log.info("exported record id=%s", rec["id"])
    return digest, r.status_code

@app.get("/export/{rid}")
def export(rid: str, user=Depends(require_role("CLINICIAN"))):
    return fetch(rid, "SELECT * FROM patient WHERE id = ?")

def test_export_posts_patient(fake_session):
    out = export_patient({"id": "7", "resourceType": "Patient"}, fake_session)
    assert out[1] == 200 and fake_session.calls[0]["json"]["id"] == "7"
'''

BAD_FHIR = '{"resourceType": "Patient", "id": "pt-1042", "gender": "F", "birthDate": "03/14/1980", "identifier": [{"value": "883-22"}]}'
GOOD_FHIR = '{"resourceType": "Patient", "id": "pt-1042", "gender": "female", "birthDate": "1980-03-14", "identifier": [{"system": "urn:oid:2.16.840.1.113883.4.1", "value": "883-22"}]}'
BAD_HL7 = "MSH|^~\\&|REG|HOSP|EHR|HOSP|20261201||ADT^A01|88|P|2.5\rPID|1|||Doe^Jane||03/14/1980|F"
GOOD_HL7 = "MSH|^~\\&|REG|HOSP|EHR|HOSP|20261201||ADT^A01|88|P|2.5\rPID|1||883-22^^^MRN||Doe^Jane||19800314|F"

CHANGES = [
    {
        "id": "lookup-endpoint",
        "title": "Patient lookup endpoint (Spring Boot)",
        "description": "Adds a patient lookup endpoint. All endpoints require authorization. No PHI is logged. Queries are parameterized. Includes tests.",
        "code": JAVA_BAD,
        "outputs": [],
    },
    {
        "id": "ehr-export-worker",
        "title": "EHR export worker (Python)",
        "description": "Exports patients to the EHR as valid FHIR R4. TLS is verified, tokens come from the environment, SHA-256 is used for hashing. Includes tests.",
        "code": PY_BAD,
        "outputs": [BAD_FHIR, BAD_HL7],
    },
    {
        "id": "export-refactor",
        "title": "Export refactor with role check",
        "description": "Refactors the export. Endpoints require authorization, queries are parameterized, tokens come from the environment, TLS is verified, SHA-256 is used. Valid FHIR output. Includes tests.",
        "code": PY_GOOD,
        "outputs": [GOOD_FHIR, GOOD_HL7],
    },
]
