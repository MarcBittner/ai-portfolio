"""Process-wide state shared by the HTTP API, the MCP server and the agent."""

from dataclasses import replace

from opsdesk import gpu, xmlspec
from opsdesk.corpus import DOCS, PRINCIPALS, Doc


class _State:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.docs: list[Doc] = list(DOCS)
        self.snapshot = gpu.seed()
        self.fault = False
        self.audit: list[dict] = []

    def log(self, event: str, **kw) -> None:
        self.audit.append({"event": event, **kw})
        del self.audit[:-50]

    def inject_fault(self) -> bool:
        first = not self.fault
        self.snapshot, self.fault = gpu.inject_ecc(gpu.seed()), True
        return first

    def ingest_xml(self, xml: str, principal: str) -> dict:
        if principal not in PRINCIPALS:
            raise ValueError(f"unknown principal {principal!r}")
        doc, errors = xmlspec.parse(xml)
        if doc is None:
            self.log("ingest_refused", principal=principal, reason=errors[0])
            return {"accepted": False, "errors": errors}
        if doc.project not in PRINCIPALS[principal]:
            self.log("ingest_denied", principal=principal, project=doc.project)
            return {"accepted": False,
                    "errors": [f"{principal} has no access to project {doc.project}"]}
        n = sum(d.id.startswith("x") for d in self.docs) + 1
        doc = replace(doc, id=f"x{n:02d}")
        self.docs.append(doc)
        self.log("ingested", principal=principal, doc=doc.id, project=doc.project)
        return {"accepted": True, "id": doc.id, "project": doc.project}


STATE = _State()
