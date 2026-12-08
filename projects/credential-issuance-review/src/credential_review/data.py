"""Three synthetic customer engagements. Everything here is fictional."""

from __future__ import annotations

import copy
from datetime import date
from typing import Any

AS_OF = date(2026, 12, 1)

BASE_MAPPING: dict[str, Any] = {
    "issuer_url": "https://issuer.example.gov",
    "status_list_url": "https://issuer.example.gov/status/1",
    "alg": "ES256",
    "tx_code": True,
    "include_ssn": False,
    "date_format": "%m/%d/%Y",
    "dsc_not_after": "2032-06-30",
    "validity_days": 365,
    "digest_alg": "SHA-256",
    "doctype": "org.iso.18013.5.1.mDL",
}

CUSTOMERS: dict[str, dict[str, Any]] = {
    "motor-vehicles": {
        "id": "motor-vehicles",
        "name": "State motor-vehicles agency",
        "blurb": "Mobile driving licence on phone wallets. Clean engagement.",
        "format": "mdoc",
        "credential_type": "MobileDrivingLicence",
        "requirements": [
            "Issue a mobile driving licence to a phone wallet that follows ISO 18013-5.",
            "Holders must prove they are over 21 without showing their birth date.",
            "A credential must be revocable within 15 minutes of a licence suspension.",
            "Signing keys stay in the agency HSM and never leave it.",
            "Licence records come from the existing mainframe export, read nightly.",
            "Issuance works with third-party wallets on iOS and Android.",
        ],
        "environment": [
            "Licence master: Oracle 11g on a mainframe, nightly fixed-width export, dates MM/DD/YYYY.",
            "Signing: network HSM, firmware change freeze until March.",
            "Identity proofing happens in person at 14 county offices.",
            "Wallets: third-party apps on iOS and Android, no agency app.",
        ],
        "logs": [
            "2026-11-18 02:10:03 export ok rows=4",
            "2026-11-18 02:10:09 issuer ok 4 credentials signed with ES256",
            "2026-11-18 02:10:10 wallet-test: offer accepted, tx_code entered",
        ],
        "records": [
            {"id": "MV-1001", "family_name": "Okafor", "given_name": "Ada",
             "birth_date": "03/14/1989", "issue_date": "05/20/2026", "expiry_date": "05/20/2031",
             "document_number": "D8800123"},
            {"id": "MV-1002", "family_name": "Lindqvist", "given_name": "Per",
             "birth_date": "11/02/2006", "issue_date": "06/01/2026", "expiry_date": "06/01/2031",
             "document_number": "D8800124"},
            {"id": "MV-1003", "family_name": "Reyes", "given_name": "Marisol",
             "birth_date": "07/30/1975", "issue_date": "02/13/2026", "expiry_date": "02/13/2031",
             "document_number": "D8800125"},
        ],
        "mapping": {**BASE_MAPPING, "issuer_url": "https://licence.example.gov",
                    "status_list_url": "https://licence.example.gov/status/1"},
    },
    "licensing-board": {
        "id": "licensing-board",
        "name": "County professional licensing board",
        "blurb": "Professional licence as a W3C credential for employers. Clean engagement.",
        "format": "vc",
        "credential_type": "ProfessionalLicence",
        "requirements": [
            "Issue professional licences as W3C Verifiable Credentials 2.0.",
            "Employers verify a licence offline, without calling the board.",
            "A revoked licence must show as revoked within one day.",
            "Do not disclose the licensee's home address or national id to employers.",
            "Licensees receive the credential by an OpenID4VCI offer with a one-time code.",
            "Licence data is read from the PostgreSQL licence registry through its REST API.",
        ],
        "environment": [
            "Registry: PostgreSQL 14 behind a REST API, ISO 8601 dates.",
            "Signing key in cloud KMS, ES256 only.",
            "Employers run mixed verifier software, some Java and some JavaScript.",
        ],
        "logs": [
            "2026-11-20 09:00:01 registry fetch ok rows=3",
            "2026-11-20 09:00:04 issuer ok 3 credentials signed with ES256",
        ],
        "records": [
            {"id": "LB-2001", "family_name": "Nakamura", "given_name": "Hiro",
             "issue_date": "2025-09-15", "expiry_date": "2028-09-15", "licence_number": "RN-55120",
             "profession": "Registered nurse"},
            {"id": "LB-2002", "family_name": "Haddad", "given_name": "Layla",
             "issue_date": "2026-01-08", "expiry_date": "2029-01-08", "licence_number": "RN-55987",
             "profession": "Registered nurse"},
            {"id": "LB-2003", "family_name": "Brandt", "given_name": "Jonas",
             "issue_date": "2024-04-30", "expiry_date": "2027-04-30", "licence_number": "EL-20331",
             "profession": "Electrician"},
        ],
        "mapping": {**BASE_MAPPING, "date_format": "%Y-%m-%d", "validity_days": 1095,
                    "issuer_url": "https://licences.example.gov",
                    "status_list_url": "https://licences.example.gov/status/1"},
    },
    "workforce-agency": {
        "id": "workforce-agency",
        "name": "State workforce agency",
        "blurb": "Benefits-eligibility credential from a COBOL export. Integration is broken.",
        "format": "vc",
        "credential_type": "BenefitsEligibility",
        "requirements": [
            "Issue a benefits-eligibility credential as a W3C Verifiable Credential 2.0.",
            "A credential must be revocable the same day eligibility ends.",
            "Claimants share only their eligibility status, never their social security number.",
            "Issuance uses an OpenID4VCI pre-authorized offer protected by a one-time code.",
            "Claim records come from the benefits batch export on the mainframe.",
            "Signing certificates come from the state PKI and must outlive every credential.",
        ],
        "environment": [
            "Benefits system: COBOL batch on a mainframe, flat export, dates MM/DD/YYYY.",
            "The issuer sits behind a load balancer that terminates TLS late; staging is plain HTTP.",
            "Signing certificate from the state PKI expires 2027-03-31.",
            "Sandbox reachable only over VPN; partner wallet testing is weekly.",
        ],
        "logs": [
            "2026-11-18 02:10:03 export ok rows=4",
            "2026-11-18 02:10:07 issuer WARN time data '05/14/2025' does not match format "
            "'%d/%m/%Y' (record WA-3002)",
            "2026-11-18 02:10:07 issuer WARN time data '12/28/2026' does not match format "
            "'%d/%m/%Y' (record WA-3003)",
            "2026-11-18 02:10:08 issuer WARN STATUS_LIST_URL not set, credentialStatus omitted",
            "2026-11-18 02:10:09 issuer ok 2 credentials signed with ES256",
            "2026-11-19 14:02:11 wallet-test: offer rejected, tx_code required by wallet profile",
            "2026-11-19 14:05:40 wallet-test: issuer metadata fetched over http, wallet refused",
        ],
        "records": [
            {"id": "WA-3001", "family_name": "Whitfield", "given_name": "Dana",
             "issue_date": "04/03/2026", "expiry_date": "10/03/2026", "case_number": "BEN-77120",
             "ssn": "000-00-0000"},
            {"id": "WA-3002", "family_name": "Osei", "given_name": "Kwame",
             "issue_date": "05/14/2026", "expiry_date": "11/14/2026", "case_number": "BEN-77131",
             "ssn": "000-00-0001"},
            {"id": "WA-3003", "family_name": "Marchetti", "given_name": "Elena",
             "issue_date": "06/28/2026", "expiry_date": "12/28/2027", "case_number": "BEN-77145",
             "ssn": "000-00-0002"},
            {"id": "WA-3004", "family_name": "Ng", "given_name": "Mei",
             "issue_date": "01/09/2026", "expiry_date": "07/09/2026", "case_number": "BEN-77150",
             "ssn": "000-00-0003"},
        ],
        "mapping": {**BASE_MAPPING, "issuer_url": "http://benefits-issuer.example.gov",
                    "status_list_url": None, "tx_code": False, "include_ssn": True,
                    "date_format": "%d/%m/%Y", "dsc_not_after": "2027-03-31",
                    "validity_days": 540},
    },
}


def customer(cid: str, patches: dict[str, Any] | None = None) -> dict[str, Any]:
    c = copy.deepcopy(CUSTOMERS[cid])
    c["mapping"].update(patches or {})
    return c
