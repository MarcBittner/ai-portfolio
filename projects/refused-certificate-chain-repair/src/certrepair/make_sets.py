"""Make the five sample certificate sets with openssl. Every name in them is made up."""

import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

HOST = "app01.corp.example"
OTHER = "portal.corp.example"
# sample id -> the name the client asks for
SAMPLES = {
    "missing-middle": HOST,
    "expired": HOST,
    "wrong-name": OTHER,
    "not-for-servers": HOST,
    "withdrawn": HOST,
}

CONFIG = """
[ca]
default_ca = c
[c]
database = index.txt
new_certs_dir = .
rand_serial = yes
unique_subject = no
default_md = sha256
default_crl_days = 1825
policy = any
email_in_dn = no
[any]
commonName = supplied
[req]
distinguished_name = dn
[dn]
[root]
basicConstraints = critical,CA:TRUE
keyUsage = critical,keyCertSign,cRLSign
subjectKeyIdentifier = hash
[middle]
basicConstraints = critical,CA:TRUE,pathlen:0
keyUsage = critical,keyCertSign,cRLSign
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
"""

LEAF = """
[leaf]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = {use}
subjectAltName = {san}
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid
"""


def make_sets(out: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        _build(Path(tmp), Path(out))


def _build(work: Path, out: Path) -> None:
    now = datetime.now(UTC)

    def run(*args: str) -> None:
        subprocess.run(["openssl", *args], cwd=work, check=True, capture_output=True)

    def stamp(days: int) -> str:
        return (now + timedelta(days=days)).strftime("%Y%m%d%H%M%SZ")

    def request(name: str, cn: str) -> None:
        run("req", "-new", "-newkey", "rsa:2048", "-nodes", "-config", "ca.cnf",
            "-keyout", f"{name}.key", "-out", f"{name}.csr", "-subj", f"/CN={cn}")

    def sign(name: str, ext: str, issuer: str, start: int, end: int, extfile: str = "ca.cnf"):
        signer = ["-selfsign", "-keyfile", f"{name}.key"] if issuer == name else \
            ["-cert", f"{issuer}.pem", "-keyfile", f"{issuer}.key"]
        run("ca", "-batch", "-notext", "-config", "ca.cnf", *signer, "-in", f"{name}.csr",
            "-out", f"{name}.pem", "-startdate", stamp(start), "-enddate", stamp(end),
            "-extfile", extfile, "-extensions", ext)

    def leaf(name: str, names: list[str], use="serverAuth", start=-1, end=1825):
        request(name, names[0])
        san = ",".join(f"DNS:{n}" for n in names)
        (work / f"{name}.cnf").write_text(LEAF.format(use=use, san=san))
        sign(name, "leaf", "middle", start, end, f"{name}.cnf")

    (work / "ca.cnf").write_text(CONFIG)
    (work / "index.txt").touch()
    request("root", "Example Root CA")
    sign("root", "root", "root", -800, 7300)
    request("middle", "Example Issuing CA")
    sign("middle", "middle", "root", -700, 3650)

    leaf("good", [HOST])
    leaf("old", [HOST], start=-400, end=-35)
    leaf("both", [HOST, OTHER])
    leaf("client", [HOST], use="clientAuth")
    leaf("withdrawn", [HOST])
    leaf("reissued", [HOST])
    ca = ["-config", "ca.cnf", "-cert", "middle.pem", "-keyfile", "middle.key"]
    run("ca", *ca, "-revoke", "withdrawn.pem", "-crl_reason", "keyCompromise")
    run("ca", *ca, "-gencrl", "-out", "crl.pem")

    # sample -> (server certificate the server has, the repaired one)
    leaves = {
        "missing-middle": ("good", "good"),
        "expired": ("old", "good"),
        "wrong-name": ("good", "both"),
        "not-for-servers": ("client", "good"),
        "withdrawn": ("withdrawn", "reissued"),
    }
    for sample, pair in leaves.items():
        for state, name in zip(("broken", "fixed"), pair, strict=True):
            folder = out / sample / state
            shutil.rmtree(folder, ignore_errors=True)
            folder.mkdir(parents=True)
            shutil.copy(work / f"{name}.pem", folder / "server.pem")
            shutil.copy(work / "root.pem", folder / "root.pem")
            shutil.copy(work / "crl.pem", folder / "crl.pem")
            if not (sample == "missing-middle" and state == "broken"):
                shutil.copy(work / "middle.pem", folder / "intermediate.pem")


if __name__ == "__main__":
    make_sets(Path(sys.argv[1]))
