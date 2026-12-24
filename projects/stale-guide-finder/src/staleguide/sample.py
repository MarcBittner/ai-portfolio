"""The invented agency app: three versions of one solution and six guides."""

from __future__ import annotations

import io
import zipfile
from functools import cache
from pathlib import Path

ROOT = Path(__file__).parent / "sample"
RELEASES = {"1.7": "2026-10-05", "1.8": "2027-01-14", "1.8.1": "2027-01-21"}
TODAY = {"1.7": "2027-01-13", "1.8": "2027-01-19", "1.8.1": "2027-01-21"}
TITLES = {
    "approval-sop": "SOP: Purchase Request Approval",
    "requester-guide": "Requester Guide",
    "approver-quick-reference": "Approver Quick Reference",
    "administrator-guide": "Administrator Guide",
    "new-staff-faq": "New Staff FAQ",
    "receiving-job-aid": "Receiving Job Aid",
}


@cache
def _files(label: str) -> dict[str, str]:
    """Each folder holds only the files that release changed."""
    out: dict[str, str] = {}
    for step in list(RELEASES)[: list(RELEASES).index(label) + 1]:
        for p in sorted((ROOT / step).rglob("*")):
            if p.is_file() and p.name != "notice.txt":
                out[p.relative_to(ROOT / step).as_posix()] = p.read_text("utf-8")
    return out


def version(label: str) -> dict:
    notice = ROOT / label / "notice.txt"
    return {"label": label, "approved_on": RELEASES[label], "files": dict(_files(label)),
            "notice": notice.read_text("utf-8") if notice.exists() else ""}


def sample_state(live: str = "1.8") -> dict:
    labels = list(RELEASES)[: list(RELEASES).index(live) + 1]
    documents = []
    for k, title in TITLES.items():
        text = (ROOT / "docs" / f"{k}.md").read_text("utf-8")
        documents.append({"id": k, "title": title, "text": text, "original": text})
    return {"versions": [version(x) for x in labels], "documents": documents,
            "as_of": TODAY[live], "standard": 95, "rulings": [], "signoffs": {}, "approvals": {}}


def _zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for path, text in files.items():
            z.writestr(path, text)
    return buffer.getvalue()


def solution_zip(label: str) -> bytes:
    """The same layout as an exported solution: the app is an .msapp inside the .zip."""
    files, app = {}, {}
    roles = []
    for path, text in _files(label).items():
        if path.startswith("CanvasApps/"):
            app["Src\\" + path.split("/")[-1]] = text
        elif path.startswith("Roles/"):
            roles.append(text.split("?>\n", 1)[1])
        else:
            files[path] = text
    files["customizations.xml"] = (
        "<ImportExportXml>\n<Roles>\n" + "".join(roles) + "</Roles>\n</ImportExportXml>\n")
    files["solution.xml"] = (
        "<ImportExportXml><SolutionManifest><UniqueName>PurchaseRequests</UniqueName>"
        f"<Version>{label}</Version><Managed>0</Managed></SolutionManifest></ImportExportXml>\n")
    buffer = io.BytesIO(_zip(files))
    with zipfile.ZipFile(buffer, "a", zipfile.ZIP_DEFLATED) as z:
        z.writestr("CanvasApps/cr1_purchaserequests_DocumentUri.msapp", _zip(app))
    return buffer.getvalue()
