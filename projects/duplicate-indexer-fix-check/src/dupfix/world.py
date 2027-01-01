"""The six made-up servers. Each is built the way its history says: started, renamed, started again."""

import json
from pathlib import Path

from . import compose

HEAD = 3000  # the newest block of the made-up chains

# total, system, cache and cache-given-back are set; so is the disk size. Program memory is measured.
SERVERS = {
    "server-1": {"total_mb": 64, "system_mb": 16, "cache_mb": 10, "cache_back_mb": 8, "disk_mb": 6.0},
    "server-2": {"total_mb": 80, "system_mb": 20, "cache_mb": 14, "cache_back_mb": 10, "disk_mb": 6.0},
    "server-3": {"total_mb": 68, "system_mb": 22, "cache_mb": 8, "cache_back_mb": 4, "disk_mb": 3.1},
    "server-4": {"total_mb": 58, "system_mb": 24, "cache_mb": 8, "cache_back_mb": 4, "disk_mb": 3.1},
    "server-5": {"total_mb": 80, "system_mb": 20, "cache_mb": 14, "cache_back_mb": 10, "disk_mb": 6.0},
    "server-6": {"total_mb": 68, "system_mb": 12, "cache_mb": 30, "cache_back_mb": 24, "disk_mb": 6.0},
}
OLD_FOLDER, NEW_FOLDER = "indexer", "chain-indexer"
# For servers where the folder was renamed: which of the two projects the apps ask.
RENAMED = {"server-2": OLD_FOLDER, "server-3": NEW_FOLDER, "server-4": NEW_FOLDER}
WITH_SHIPPER = ("server-3", "server-6")


def compose_file(network="main", start_block=1, name=None):
    text = f"name: {name}\n" if name else ""
    text += (
        "services:\n"
        "  indexer:\n"
        "    image: indexer:1\n"
        "    environment:\n"
        f"      NETWORK: {network}\n"
        f"      START_BLOCK: {start_block}\n"
        f"      HEAD_BLOCK: {HEAD}\n"
        "      HOLD_MB: 3\n"
        "    ports:\n"
        '      - "8545"\n'
        "    volumes:\n"
        "      - data:/var/lib/indexer\n"
    )
    return text + "volumes:\n  data:\n"


SHIPPER_FILE = "services:\n  log-shipper:\n    image: log-shipper:1\n    environment:\n      HOLD_MB: 2\n"


def write(folder, text):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "compose.yaml").write_text(text)
    return folder


def build(root, layout=None, beat=None, spawn=compose.spawn_detached):
    """Create the server folders under `root`, start their programs and return what the apps ask.

    `layout` maps a server to the project its apps ask, for servers whose folder was renamed.
    """
    renamed = RENAMED if layout is None else layout
    asked = {}
    for name, size in SERVERS.items():
        server = Path(root) / name
        server.mkdir(parents=True)
        (server / "server.json").write_text(json.dumps(size))

        def up(folder, server=server):
            return compose.up(server, folder, beat=beat, spawn=spawn)[0]

        if name == "server-5":
            main = up(write(server / "indexer-main", compose_file("main")))
            test = up(write(server / "indexer-test", compose_file("test")))
            asked[name] = [main, test]
        elif name in renamed:
            old = write(server / OLD_FOLDER, compose_file())
            up(old)
            old.rename(server / NEW_FOLDER)
            # Server 4's new copy was told to start later, so the first 14 blocks stay with the old one.
            start = 15 if name == "server-4" else 1
            up(write(server / NEW_FOLDER, compose_file(start_block=start)))
            asked[name] = [renamed[name]]
        else:
            asked[name] = [up(write(server / OLD_FOLDER, compose_file()))]
        if name in WITH_SHIPPER:
            up(write(server / "logs", SHIPPER_FILE))
    return asked
