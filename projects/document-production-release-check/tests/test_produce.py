"""What the other side would get: read the file back."""

import csv
import io
import zipfile

from sendcheck import produce

COLUMNS = ["DocBeg", "DocEnd", "DocBegAttach", "DocEndAttach", "Custodian", "Additional Custodians", "MD5Hash"]


def read_back(blob: bytes):
    z = zipfile.ZipFile(io.BytesIO(blob))
    lines = z.read("production.dat").decode("utf-8").split("\r\n")
    rows = [[v.strip("\xfe") for v in line.split("\x14")] for line in lines if line]
    log = list(csv.DictReader(io.StringIO(z.read("kept_back.csv").decode("utf-8"))))
    return rows[0], [dict(zip(rows[0], r, strict=True)) for r in rows[1:]], log


def decided(store, action):
    return {h.family: action for h in store.run(6500).holds}


def test_only_going_files_and_every_number_once(store):
    run = store.run(6500, decided(store, "keep"))
    header, rows, log = read_back(produce.package(store, run))
    assert header == COLUMNS
    going = sorted(store.file(i)["md5"] for i in run.places["going"])
    assert sorted(r["MD5Hash"] for r in rows) == going
    stopped = {store.file(i)["md5"] for i in run.places["kept"] + run.places["held"]}
    assert not stopped & {r["MD5Hash"] for r in rows}
    numbers = [r["DocBeg"] for r in rows]
    assert numbers == [f"SUP{n:07d}" for n in range(1, len(rows) + 1)]
    assert len(log) == len(run.places["kept"])


def test_attachments_follow_their_email(store):
    run = store.run(6500, decided(store, "keep"))
    _, rows, _ = read_back(produce.package(store, run))
    ranged = [r for r in rows if r["DocBegAttach"]]
    assert ranged
    first = ranged[0]
    inside = [r for r in rows if r["DocBegAttach"] == first["DocBegAttach"]]
    assert inside[0]["DocBeg"] == first["DocBegAttach"] and inside[-1]["DocEnd"] == first["DocEndAttach"]
    assert len(inside) > 1


def test_the_kept_back_list_gives_nothing_away(store):
    run = store.run(6500, decided(store, "keep"))
    _, _, log = read_back(produce.package(store, run))
    text = " ".join(" ".join(r.values()) for r in log).lower()
    for i in run.places["kept"]:
        f = store.file(i)
        assert f["title"].lower() not in text or len(f["title"]) < 8
        assert not f["text"] or f["text"][-60:].lower() not in text
