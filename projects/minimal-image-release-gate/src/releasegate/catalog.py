"""Invented package archive, advisories and image definitions. Nothing here describes a real release."""

PLATFORMS = ("amd64", "arm64")


def _pkg(version: str, slices: dict, extra: dict | None = None) -> dict:
    """slices: name -> [(path, mode, size_kib)]. `extra` files arrive only when the whole package is installed."""
    return {"version": version, "slices": slices, "extra": extra or []}


ARCHIVE = {
    "base-files": _pkg("13ubuntu10", {"base": [("etc/os-release", 0o644, 4), ("etc/passwd", 0o644, 4)]},
                       [("usr/share/doc/base-files/README", 0o644, 380)]),
    "ca-certificates": _pkg("20240203", {"data": [("etc/ssl/certs/ca-certificates.crt", 0o644, 220)]},
                            [("usr/sbin/update-ca-certificates", 0o755, 900)]),
    "libc6": _pkg("2.39-0ubuntu8", {"libs": [("usr/lib/libc.so.6", 0o755, 2100)]},
                  [("usr/share/locale/locales.tar", 0o644, 11000)]),
    "libssl3": _pkg("3.0.13-0ubuntu3.4", {"libs": [("usr/lib/libssl.so.3", 0o644, 690),
                                                   ("usr/lib/libcrypto.so.3", 0o644, 4400)]},
                    [("usr/share/doc/libssl3/changelog", 0o644, 600)]),
    "libexpat1": _pkg("2.6.1-2ubuntu0.1", {"libs": [("usr/lib/libexpat.so.1", 0o644, 180)]}),
    "bash": _pkg("5.2.21-2ubuntu4", {"bins": [("usr/bin/bash", 0o755, 1400), ("usr/bin/sh", 0o755, 130)]},
                 [("usr/share/doc/bash/manual", 0o644, 4200)]),
    "apt": _pkg("2.7.14build2", {"bins": [("usr/bin/apt", 0o755, 4100), ("usr/bin/dpkg", 0o755, 320)]},
                [("var/cache/apt/pkgcache.bin", 0o666, 21000)]),
    "passwd": _pkg("1:4.13+dfsg1-4ubuntu3", {"bins": [("usr/bin/passwd", 0o4755, 64), ("usr/bin/su", 0o4755, 56)]}),
    "nginx": _pkg("1.24.0-2ubuntu7", {"bins": [("usr/sbin/nginx", 0o755, 1300), ("etc/nginx/nginx.conf", 0o644, 4)]},
                  [("usr/share/nginx/html/index.html", 0o644, 40)]),
    "redis-server": _pkg("5:7.0.15-1build2", {"bins": [("usr/bin/redis-server", 0o755, 1900)]}),
    "python3.12": _pkg("3.12.3-1ubuntu0.4", {"core": [("usr/bin/python3.12", 0o755, 7800),
                                                      ("usr/lib/python3.12/os.py", 0o644, 9000)]},
                       [("usr/lib/python3.12/test/tests.tar", 0o644, 27000)]),
    "fluent-bit": _pkg("3.0.4-0ubuntu1", {"bins": [("usr/bin/fluent-bit", 0o755, 9800)]}),
}

# Versions published after the images now in the stable channel were built.
FIXES = {"libssl3": "3.0.13-0ubuntu3.5", "libexpat1": "2.6.1-2ubuntu0.3"}

ADVISORIES = [
    {"id": "DEMO-2026-0101", "package": "libssl3", "severity": "critical", "fixed": "3.0.13-0ubuntu3.5",
     "title": "Crafted certificate crashes the TLS handshake"},
    {"id": "DEMO-2026-0114", "package": "libexpat1", "severity": "high", "fixed": "2.6.1-2ubuntu0.3",
     "title": "Deeply nested XML exhausts memory"},
    {"id": "DEMO-2026-0127", "package": "libc6", "severity": "low", "fixed": None,
     "title": "Locale parsing over-read, no upstream fix yet"},
]

_COMMON = "base-files_base, ca-certificates_data, libc6_libs, libssl3_libs"


def _definition(name: str, version: str, packages: str, command: str, port: int | None, budget: int,
                user: str | None = "_daemon_") -> str:
    lines = [f"name: {name}", f'version: "{version}"', "base: ubuntu@24.04", "platforms: [amd64, arm64]"]
    if user:
        lines.append(f"run-user: {user}")
    lines += ["services:", f"  {name}:", f"    command: {command}"]
    if port:
        lines.append(f"    port: {port}")
    lines += ["parts:", "  runtime:", f"    stage-packages: [{packages}]", f"size-budget-mb: {budget}", ""]
    return "\n".join(lines)


DEFINITIONS = {
    "nginx": _definition("nginx", "1.24", f"{_COMMON}, nginx_bins", "/usr/sbin/nginx", 8080, 20),
    "redis": _definition("redis", "7.0", f"{_COMMON}, redis-server_bins", "/usr/bin/redis-server", 6379, 20),
    "python": _definition("python", "3.12", f"{_COMMON}, libexpat1_libs, python3.12_core",
                          "/usr/bin/python3.12", None, 40),
    "valkey-cache": _definition("valkey-cache", "7.0", "base-files_base, libc6_libs, redis-server_bins",
                                "/usr/bin/redis-server", 6380, 15),
    "fluent-bit": _definition("fluent-bit", "3.0", f"{_COMMON}, fluent-bit_bins, bash, passwd",
                              "/usr/bin/fluent-bit", 2020, 18, user=None),
}
