"""A record of who approved which file as the new last good one."""

import datetime
import getpass
import hashlib
import importlib.util
import json
from pathlib import Path

from lastgood.cli import save
from lastgood.profile import profile


def log_path(profile_path):
    return Path(profile_path).with_name("lastgood-approvals.jsonl")


def entries(profile_path):
    try:
        with open(log_path(profile_path), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        return []


def approver(args):
    """A checked account when sign-in is installed, otherwise only a name somebody typed."""
    for package in ("lastgood", "lastgood_team"):
        if importlib.util.find_spec(package) and importlib.util.find_spec(f"{package}.signin"):
            return importlib.import_module(f"{package}.signin").who(), True
    return args.by or getpass.getuser(), False


def label(entry):
    return f"{entry['by']} ({'signed in' if entry['verified'] else 'name not verified'})"


def run_approve(args):
    by, verified = approver(args)
    data = profile(args.file, delimiter=args.delimiter)
    digest = hashlib.sha256()
    with open(args.file, "rb") as f:
        while block := f.read(1 << 20):
            digest.update(block)
    entry = {
        "when": datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "file": data["file"],
        "sha256": digest.hexdigest(),
        "by": by,
        "verified": verified,
        "note": args.note,
    }
    save(args.profile, data)
    with open(log_path(args.profile), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    print(f"Approved {entry['file']} as the last good file, by {label(entry)}.")
    return 0


def run_list(args):
    found = entries(args.profile)
    if not found:
        print("No approvals yet.")
    for e in found:
        print(f"{e['when']}  {e['file']}  {label(e)}  {e['note']}".rstrip())
    return 0


def register(command):
    c = command("approve", "record who approved FILE and make it the last good one", run_approve, "FILE")
    c.add_argument("--note", default="", help="why it was approved")
    c.add_argument("--by", help="your name, used only where sign-in is not installed")
    command("approvals", "list who approved what", run_list)
