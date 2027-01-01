"""The counting rules of a drill. The first half is pure, so each rule
can be tested on its own."""

import json
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

# Made-up targets for a made-up shop.
LIMITS = {"down_seconds": 60.0, "lost": 0, "doubled": 0}


def drop_position(text):
    """Position to stop a replay at: the start of the transaction that drops the payments table."""
    position = transaction = None
    for line in text.splitlines():
        if line.startswith("# at "):
            position = int(line[5:])
        elif line.startswith("#") and re.search(r"\tGTID \d", line):
            transaction = position
        elif re.match(r"DROP TABLE .*`?payments`?", line):
            return transaction
    return None


def count(accepted, stored):
    """accepted: keys the shop was told are paid. stored: keys in the serving database, repeats included."""
    rows = Counter(stored)
    return {"lost": len(set(accepted) - set(rows)), "doubled": sum(n - 1 for n in rows.values())}


def down_seconds(events, broke_at, now=None):
    """(seconds payments could not be taken, recovered). events: (time, accepted) in time order."""
    refused = False
    for at, ok in events:
        if at < broke_at:
            continue
        if not ok:
            refused = True
        elif refused:
            return round(at - broke_at, 1), True
    if not refused:
        return 0.0, True
    end = now if now is not None else events[-1][0]
    return round(end - broke_at, 1), False


def verdict(down, recovered, lost, doubled, failed_step, limits):
    broken = []
    if not recovered or down > limits["down_seconds"]:
        broken.append("down")
    if lost > limits["lost"]:
        broken.append("lost")
    if doubled > limits["doubled"]:
        broken.append("doubled")
    if not broken:
        return {"kept": True, "broken": []}
    return {"kept": False, "broken": broken, "step": failed_step}


# The commands below are what the playbooks call.


def binary_log(folder):
    return sorted(str(p) for p in Path(folder).glob("mysql-bin.[0-9]*"))


def decode(files, *options):
    return subprocess.run(["mariadb-binlog", *options, *files], check=True, capture_output=True, text=True).stdout


def replay(backup, sock):
    """Load what happened after the backup, up to the transaction that deleted the table."""
    backup = Path(backup)
    head = (backup / "base.sql").read_text(errors="replace")
    name, start = re.search(r"MASTER_LOG_FILE='([^']+)', MASTER_LOG_POS=(\d+)", head).groups()
    files = [f for f in binary_log(backup / "binlog") if Path(f).name >= name]
    if not files:
        sys.exit("No copy of the binary log was kept: nothing after the backup can be replayed.")
    stop = drop_position(decode(files[-1:]))
    if stop is None:
        sys.exit("The deletion is not in the copy of the binary log.")
    changes = decode(files, f"--start-position={start}", f"--stop-position={stop}")
    subprocess.run(["mariadb", "-u", "root", "-S", sock], input=changes, check=True, capture_output=True, text=True)
    Path(sock).with_name("log.replayed").touch()
    print(f"Replayed {name} from position {start} (the backup) to position {stop} (just before the deletion).")


def behind(monitor, sock, logs):
    """Fails when the primary had stopped waiting for the replica before it was lost."""
    seen = json.loads(Path(monitor).read_text())
    query = ["mariadb", "-u", "root", "-S", sock, "-N", "-e", "SELECT @@gtid_current_pos"]
    position = subprocess.run(query, check=True, capture_output=True, text=True).stdout.strip()
    have = int(position.rsplit("-", 1)[-1] or 0)
    files = binary_log(logs)
    sent = re.findall(r"\tGTID \d+-\d+-(\d+)", decode(files)) if files else []
    gap = max(int(sent[-1]) - have, 0) if sent else None
    detail = f" Transactions in the log copy that the replica does not have: {gap}." if gap is not None else ""
    if not seen["semi_sync"]:
        sys.exit("Before the loss the primary had stopped waiting for the replica (semi-synchronous "
                 f"replication was off): payments it answered may exist nowhere else.{detail}")
    print(f"Before the loss every commit waited for the replica (semi-synchronous replication was on).{detail}")


def handshake(ca):
    """One request through Nginx, checking the certificate the way a client does."""
    context = ssl.create_default_context(cafile=ca)
    try:
        with urllib.request.urlopen("https://127.0.0.1:8443/health", context=context, timeout=5) as reply:
            status = reply.status
    except urllib.error.HTTPError as error:
        status = error.code
    except OSError as error:
        sys.exit(f"TLS check failed: {getattr(error, 'reason', error)}")
    print(f"TLS handshake verified against the shop's test CA, HTTP {status}.")


if __name__ == "__main__":
    {"replay": replay, "behind": behind, "handshake": handshake}[sys.argv[1]](*sys.argv[2:])
