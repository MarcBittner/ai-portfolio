"""Send real files to php/upload.php on a real PHP, one container per version, and save what happened.

Needs Docker and the images php:8.3-cli and php:8.4-cli. Writes src/alarmcheck/data/answers.json.
"""

import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_FILE = HERE.parent / "src" / "alarmcheck" / "data" / "answers.json"
MB = 1024 * 1024
BASE = {"upload_max_filesize": "50M", "post_max_size": "55M"}
TOO_BIG_FOR_SITE = 50

# key: (PHP image, site settings or None for an image without them, code change, folder writable, plain words)
VERSIONS = {
    "live": ("8.3", BASE, None, True, "The version live now"),
    "healthy": ("8.4", BASE, None, True, "Newer PHP, settings and code right"),
    "healthy-tmp": ("8.4", {**BASE, "upload_tmp_dir": "/tmp"}, None, True, "Newer PHP, own temporary folder set"),
    "no-site-ini": ("8.4", None, None, True, "New base image without the site's settings file"),
    "small-post": ("8.4", {**BASE, "post_max_size": "8M"}, None, True, "post_max_size set to 8M"),
    "post-32": ("8.4", {**BASE, "post_max_size": "32M"}, None, True, "post_max_size set to 32M"),
    "tmp-missing": ("8.4", {**BASE, "upload_tmp_dir": "/no/such/folder"}, None, True, "upload_tmp_dir points at a folder that does not exist"),
    "not-writable": ("8.4", BASE, None, False, "The video folder may not be written to"),
    "no-files": ("8.4", {**BASE, "max_file_uploads": "0"}, None, True, "max_file_uploads set to 0"),
    "code-error": ("8.4", BASE, ("$allowed = ['mp4', 'mov'];", "$allowed = allowed_types();"), True, "A code error: a function that is not there"),
    "mp4-only": ("8.4", BASE, ("$allowed = ['mp4', 'mov'];", "$allowed = ['mp4'];"), True, "A file type check that refuses phone videos (.mov)"),
}
FILES = [(f"clip-{mb}mb.{kind}", kind, mb * MB) for mb in (1, 5, 12, 30, 40, 70) for kind in ("mp4", "mov")] + [("notes.txt", "txt", 2048)]
BOUNDARY = "clipboundary7d1f"


def send(port, name, size, cut=False):
    head = (
        f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="title"\r\n\r\nMatch clip\r\n'
        f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="video"; filename="{name}"\r\nContent-Type: application/octet-stream\r\n\r\n'
    ).encode()
    tail = f"\r\n--{BOUNDARY}--\r\n".encode()
    length = len(head) + size + len(tail)
    request = (
        f"POST /upload?name={name} HTTP/1.1\r\nHost: localhost\r\nContent-Type: multipart/form-data; boundary={BOUNDARY}\r\n"
        f"Content-Length: {length}\r\nConnection: close\r\n\r\n"
    ).encode()
    with socket.create_connection(("127.0.0.1", port), timeout=60) as s:
        s.sendall(request + head)
        left = size // 2 if cut else size
        zeros = bytes(MB)
        while left:
            s.sendall(zeros[: min(left, MB)])
            left -= min(left, MB)
        if cut:
            return length, None
        s.sendall(tail)
        answer = b""
        while chunk := s.recv(65536):
            answer += chunk
    return length, int(answer.split()[1])


def docker(*args):
    return subprocess.run(["docker", *args], check=True, capture_output=True, text=True, timeout=120).stdout.strip()


def record(key, image, settings, change, writable, words, work):
    site, out, videos = work / "site", work / "out", work / "videos"
    for d in (site, out, videos):
        d.mkdir(parents=True)
    code = (HERE / "upload.php").read_text()
    if change:
        assert change[0] in code
        code = code.replace(*change)
    (site / "upload.php").write_text(code)
    shutil.copy(HERE / "probe.php", site / "probe.php")
    shutil.copy(HERE / "router.php", site / "router.php")
    (work / "record.ini").write_text("log_errors=On\nerror_log=/out/php.log\ndisplay_errors=Off\n")
    mounts = ["-v", f"{site}:/site:ro", "-v", f"{out}:/out", "-v", f"{videos}:/videos", "-v", f"{work / 'record.ini'}:/usr/local/etc/php/conf.d/zz-record.ini:ro"]
    if settings is not None:
        (work / "site.ini").write_text("".join(f"{k}={v}\n" for k, v in settings.items()))
        mounts += ["-v", f"{work / 'site.ini'}:/usr/local/etc/php/conf.d/site.ini:ro"]
    out.chmod(0o777)
    videos.chmod(0o777 if writable else 0o755)
    box = docker("run", "-d", "--user", "65534:65534", "-p", "127.0.0.1::8000", *mounts, f"php:{image}-cli", "php", "-S", "0.0.0.0:8000", "/site/router.php")
    rows = []
    try:
        port = int(docker("port", box, "8000/tcp").split(":")[-1])
        time.sleep(1.5)
        for name, kind, size, cut in [(*f, False) for f in FILES] + [("broken.mp4", "mp4", 5 * MB, True)]:
            for leftover in [*out.iterdir(), *videos.iterdir()]:
                leftover.unlink()
            length, status = send(port, name, size, cut)
            deadline = time.time() + (3 if cut else 10)
            while not (out / "probe.json").exists() and time.time() < deadline:
                time.sleep(0.05)
            time.sleep(0.1)
            probe = json.loads((out / "probe.json").read_text()) if (out / "probe.json").exists() else None
            log = (out / "php.log").read_text() if (out / "php.log").exists() else ""
            lines = [re.sub(r"^\[[^\]]*\] ", "", line) for line in log.splitlines() if line.startswith("[")]
            saved = any(p.stat().st_size == size for p in videos.iterdir())
            rows.append({
                "version": key, "file": name, "kind": kind, "bytes": size, "content_length": length, "cut": cut, "status": status, "saved": saved,
                "script_ran": probe is not None, "post_empty": probe and probe["post_empty"], "files_empty": probe and probe["files_empty"],
                "upload_error": probe and probe["upload_error"], "fatal": probe and probe["fatal"], "log": lines[:3],
                "php": probe["php"] if probe else None,
            })
    finally:
        docker("rm", "-f", box)
    return rows


def main():
    versions, rows = {}, []
    for key, (image, settings, change, writable, words) in VERSIONS.items():
        with tempfile.TemporaryDirectory() as tmp:
            os.chmod(tmp, 0o755)
            got = record(key, image, settings, change, writable, words, Path(tmp))
        php = next(r["php"] for r in got if r["php"])
        versions[key] = {"words": words, "php": php}
        for r in got:
            r["php"] = php
        rows += got
        print(key, php, " ".join(f"{r['file']}:{r['status']}:{'saved' if r['saved'] else 'LOST'}" for r in got))
    OUT_FILE.write_text(json.dumps({"site_limit_mb": TOO_BIG_FOR_SITE, "versions": versions, "answers": rows}, indent=1) + "\n")


if __name__ == "__main__":
    main()
