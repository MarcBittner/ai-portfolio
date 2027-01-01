"""The one thing that leaves: a load file and the list of what is kept back."""

import csv
import io
import zipfile

from .checks import Run, Store
from .people import LAWYERS

SEP, QUOTE, NEWLINE = "\x14", "\xfe", "\xae"
COLUMNS = ["DocBeg", "DocEnd", "DocBegAttach", "DocEndAttach", "Custodian", "Additional Custodians", "MD5Hash"]


def line(values: list[str]) -> str:
    return SEP.join(QUOTE + v.replace("\r", "").replace("\n", NEWLINE) + QUOTE for v in values) + "\r\n"


def families(store: Store, fids: list[int]) -> list[list[int]]:
    """Files grouped by e-mail, each e-mail before its attachments."""
    out: dict[int, list[int]] = {}
    for fid in sorted(fids):
        out.setdefault(store.rows[fid]["family"], []).append(fid)
    return [sorted(v, key=lambda i: (store.rows[i]["parent"] is not None, i)) for _, v in sorted(out.items())]


def load_file(store: Store, run: Run) -> str:
    out = [line(COLUMNS)]
    n = 0
    for members in families(store, run.places["going"]):
        numbers = [f"SUP{n + i + 1:07d}" for i in range(len(members))]
        n += len(members)
        attached = (numbers[0], numbers[-1]) if len(members) > 1 else ("", "")
        for number, fid in zip(numbers, members):
            f = store.file(fid)
            others = "; ".join(store.other_custodians(fid)) if f["copy_of"] is None else ""
            out.append(line([number, number, *attached, f["custodian"], others, f["md5"]]))
    return "".join(out)


def kept_list(store: Store, run: Run) -> str:
    """Says what is kept back without saying what is in it: no subject line, no words of the text."""
    lawyers = set(LAWYERS.values())
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Date", "Author", "Recipients", "Kind", "Reason", "Description"])
    for members in families(store, run.places["kept"]):
        files = [store.file(i) for i in members]
        counsel = any(f["author"] in lawyers for f in files)
        reason = ("Legal advice from the company's lawyer (attorney-client privilege)" if counsel
                  else "Carries legal advice (attorney-client privilege)")
        for i, f in enumerate(files):
            who = "from the company's lawyer" if f["author"] in lawyers else "from an employee"
            what = "Attachment to the entry above" if i else "Message or file"
            w.writerow([f["date"], f["author_name"] or "unknown", f["recipients"], f["kind"], reason,
                        f"{what}, {who}, about the dispute. Kept back with its e-mail for the legal advice given or repeated there."])
    return buf.getvalue()


def package(store: Store, run: Run) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("production.dat", load_file(store, run).encode("utf-8"))
        z.writestr("kept_back.csv", kept_list(store, run).encode("utf-8"))
    return buf.getvalue()
