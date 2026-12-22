"""Gateway log triage by signature; every finding cites the lines it came from."""
import re

SIGNATURES = [
    ("ae", r"called-AE-title-not-recognized|unknown called AE", "Routing",
     "The PACS is calling an AE title the gateway does not answer to."),
    ("syntax", r"no presentation context|transfer syntax", "DICOM negotiation",
     "The sender offers only a transfer syntax the gateway refuses."),
    ("tls", r"TLS handshake failed|certificate verify failed", "Network security",
     "The gateway cannot verify the certificate presented on the site network."),
    ("order", r"no order found for accession", "HL7 interface",
     "Images and order carry different accession numbers, so the result has nowhere to go."),
    ("uplink", r"upload timed out|queue depth \d+ studies and rising", "Bandwidth",
     "Studies arrive faster than the site uplink can send them."),
    ("views", r"incomplete after \d+ s|received [0-3] of 4", "Study completeness",
     "Only part of the screening study reached the gateway."),
]


def diagnose(text: str) -> list[dict]:
    lines = text.splitlines()
    out = []
    for key, pattern, area, cause in SIGNATURES:
        hits = [{"line": n, "text": line.strip()} for n, line in enumerate(lines, 1)
                if re.search(pattern, line, re.IGNORECASE)]
        if hits:
            out.append({"key": key, "area": area, "cause": cause, "evidence": hits[:3]})
    return out
