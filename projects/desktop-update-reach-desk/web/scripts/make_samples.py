"""Rebuilds the sample releases in public/samples with real packaging tools.

Needs makensis, osslsigncode, rcodesign, ziglang and the Python package cryptography.
Keys are made fresh in a temporary folder and thrown away with it.
Run: python make_samples.py --rcodesign PATH --zig "PATH/python -m ziglang"
"""

import argparse
import base64
import gzip
import hashlib
import json
import plistlib
import shlex
import shutil
import subprocess
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

OUT = Path(__file__).resolve().parent.parent / "public" / "samples"
OLD, NEW, TEAM = "Cuebird Software Ltd", "Cuebird Inc", "K7Q4V2M9TX"
OLD_ADDRESS, NEW_ADDRESS = "https://updates.cuebird.example/win", "https://updates.cuebird.example/win-2"
MAC_ADDRESS = "https://updates.cuebird.example/mac"

NSI = """Unicode true
Name "Cuebird {version}"
OutFile "{out}"
RequestExecutionLevel user
SilentInstall silent
VIProductVersion "{version}.0"
VIAddVersionKey "ProductName" "Cuebird"
VIAddVersionKey "ProductVersion" "{version}"
VIAddVersionKey "FileVersion" "{version}"
VIAddVersionKey "FileDescription" "Sample installer, installs nothing"
VIAddVersionKey "LegalCopyright" "Sample"
Section
  DetailPrint "Build {tag}. This sample installs nothing."
SectionEnd
"""


def run(*args):
    subprocess.run([str(a) for a in args], check=True, stdout=subprocess.DEVNULL)


def certificate(folder, name, subject, start, end, usage):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    dn = x509.Name([x509.NameAttribute(oid, value) for oid, value in subject])
    cert = (
        x509.CertificateBuilder().subject_name(dn).issuer_name(dn).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(start).not_valid_after(end)
        .add_extension(x509.ExtendedKeyUsage([usage]), critical=True)
        .add_extension(x509.KeyUsage(True, False, False, False, False, False, False, False, False), critical=True)
        .sign(key, hashes.SHA256())
    )
    pem, key_pem = folder / f"{name}.pem", folder / f"{name}.key"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_pem.write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return pem, key_pem


def sha512(data):
    return base64.b64encode(hashlib.sha512(data).digest()).decode()


def blockmap(path):
    data = path.read_bytes()
    blocks = [data[i:i + 16384] for i in range(0, len(data), 16384)]
    body = {"version": "2", "files": [{
        "name": "file", "offset": 0,
        "checksums": [base64.b64encode(hashlib.blake2b(b, digest_size=18).digest()).decode() for b in blocks],
        "sizes": [len(b) for b in blocks],
    }]}
    path.with_name(path.name + ".blockmap").write_bytes(gzip.compress(json.dumps(body).encode(), mtime=0))


def feed(path, version, files, released, minimum=None):
    lines = [f"version: {version}", "files:"]
    for file in files:
        data = file.read_bytes()
        lines += [f"  - url: {file.name}", f"    sha512: {sha512(data)}", f"    size: {len(data)}"]
    lines += [f"path: {files[0].name}", f"sha512: {sha512(files[0].read_bytes())}"]
    if minimum:
        lines.append(f"minimumSystemVersion: {minimum}")
    path.write_text("\n".join([*lines, f"releaseDate: '{released}'"]) + "\n")


def app_update(address, publishers):
    text = f"provider: generic\nurl: {address}\nupdaterCacheDirName: cuebird-updater\n"
    return text + ("publisherName:\n" + "".join(f"  - {p}\n" for p in publishers) if publishers else "")


class Maker:
    def __init__(self, tools, tmp):
        self.tools, self.tmp = tools, tmp
        code = ExtendedKeyUsageOID.CODE_SIGNING

        def subject(name):
            return [(NameOID.COUNTRY_NAME, "IE"), (NameOID.LOCALITY_NAME, "Galway"),
                    (NameOID.ORGANIZATION_NAME, name), (NameOID.COMMON_NAME, name)]

        self.old = certificate(tmp, "old", subject(OLD), utc(2023, 5, 2), utc(2026, 4, 30), code)
        self.new = certificate(tmp, "new", subject(NEW), utc(2026, 2, 10), utc(2027, 5, 15), code)
        self.tsa = certificate(tmp, "tsa", [(NameOID.COMMON_NAME, "Sample Time Stamping")],
                               utc(2020, 1, 1), utc(2036, 1, 1), ExtendedKeyUsageOID.TIME_STAMPING)
        self.apple = certificate(
            tmp, "apple",
            [(NameOID.COMMON_NAME, f"Developer ID Application: {OLD} ({TEAM})"),
             (NameOID.ORGANIZATIONAL_UNIT_NAME, TEAM), (NameOID.ORGANIZATION_NAME, OLD), (NameOID.COUNTRY_NAME, "IE")],
            utc(2024, 1, 10), utc(2029, 1, 10), code)
        for arch, target in (("arm64", "aarch64-macos"), ("x64", "x86_64-macos")):
            source = tmp / "main.c"
            source.write_text("int main(void) { return 0; }\n")
            run(*shlex.split(tools.zig), "cc", "-target", target, "-Os", "-s", source, "-o", tmp / f"cuebird-{arch}")

    def installer(self, folder, version, tag):
        folder.mkdir(parents=True, exist_ok=True)
        exe = folder / f"Cuebird-Setup-{version}.exe"
        script = self.tmp / "setup.nsi"
        script.write_text(NSI.format(version=version, out=exe, tag=tag))
        run("makensis", "-V1", script)
        return exe

    def sign(self, exe, cert, when):
        signed = exe.with_suffix(".signed")
        stamp = int(when.timestamp())
        run("osslsigncode", "sign", "-certs", cert[0], "-key", cert[1], "-h", "sha256", "-n", "Cuebird",
            "-TSA-certs", self.tsa[0], "-TSA-key", self.tsa[1], "-TSA-time", stamp, "-time", stamp,
            "-in", exe, "-out", signed)
        signed.replace(exe)

    def unpacked(self, folder, address, publishers):
        path = folder / "win-unpacked" / "resources" / "app-update.yml"
        path.parent.mkdir(parents=True)
        path.write_text(app_update(address, publishers))

    def mac(self, folder, version, arch):
        folder.mkdir(parents=True, exist_ok=True)
        app = self.tmp / f"{version}-{arch}" / "Cuebird.app"
        (app / "Contents" / "MacOS").mkdir(parents=True)
        (app / "Contents" / "Resources").mkdir()
        shutil.copy(self.tmp / f"cuebird-{arch}", app / "Contents" / "MacOS" / "Cuebird")
        (app / "Contents" / "Info.plist").write_bytes(plistlib.dumps({
            "CFBundleExecutable": "Cuebird", "CFBundleIdentifier": "example.cuebird.desktop",
            "CFBundleName": "Cuebird", "CFBundlePackageType": "APPL", "CFBundleShortVersionString": version,
            "CFBundleVersion": version, "LSMinimumSystemVersion": "12.0",
            "NSMicrophoneUsageDescription": "Cuebird listens to the call to show hints.",
        }))
        (app / "Contents" / "Resources" / "app-update.yml").write_text(app_update(MAC_ADDRESS, []))
        run(self.tools.rcodesign, "sign", "--pem-file", self.apple[0], "--pem-file", self.apple[1],
            "--team-name", TEAM, "--code-signature-flags", "runtime", "--timestamp-url", "none", app)
        # Only Apple can issue a real ticket. This stand-in has the file name and the magic of one.
        (app / "Contents" / "CodeResources").write_bytes(b"s8ch" + b"sample ticket, not issued by Apple")
        path = folder / f"Cuebird-{version}{'-arm64' if arch == 'arm64' else ''}-mac.zip"
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for item in sorted(app.rglob("*")):
                if item.is_file():
                    info = zipfile.ZipInfo(str(item.relative_to(app.parent)), (2026, 3, 13, 12, 0, 0))
                    info.external_attr = (0o755 if item.parent.name == "MacOS" else 0o644) << 16
                    archive.writestr(info, item.read_bytes(), zipfile.ZIP_DEFLATED)
        blockmap(path)
        return path


def utc(*parts):
    return datetime(*parts, tzinfo=UTC)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rcodesign", default="rcodesign")
    parser.add_argument("--zig", default="zig")
    tools = parser.parse_args()
    shutil.rmtree(OUT, ignore_errors=True)
    with tempfile.TemporaryDirectory() as tmp:
        make = Maker(tools, Path(tmp))

        built = OUT / "signed-by-hand"
        exe = make.installer(built, "1.9.0", "4100")
        blockmap(exe)
        feed(built / "latest.yml", "1.9.0", [exe], "2026-03-13T15:02:11.000Z")
        make.sign(exe, make.new, utc(2026, 3, 13, 17, 40))
        make.unpacked(built, OLD_ADDRESS, [NEW])
        zips = [make.mac(built, "1.9.0", "arm64"), make.mac(built, "1.9.0", "x64")]
        feed(built / "latest-mac.yml", "1.9.0", zips, "2026-03-13T14:21:40.000Z", "21.0.0")

        bridge = OUT / "bridge"
        exe = make.installer(bridge, "1.8.5", "4107")
        make.sign(exe, make.old, utc(2026, 3, 16, 10, 5))
        blockmap(exe)
        feed(bridge / "latest.yml", "1.8.5", [exe], "2026-03-16T10:06:02.000Z")
        make.unpacked(bridge, NEW_ADDRESS, [OLD, NEW])

        rebuilt = OUT / "rebuilt"
        exe = make.installer(rebuilt, "1.9.0", "4108")
        make.sign(exe, make.new, utc(2026, 3, 16, 10, 30))
        blockmap(exe)
        feed(rebuilt / "latest.yml", "1.9.0", [exe], "2026-03-16T10:31:20.000Z")
        make.unpacked(rebuilt, NEW_ADDRESS, [NEW])

        runners = OUT / "two-mac-runners"
        exe = make.installer(runners, "1.8.6", "4021")
        make.sign(exe, make.old, utc(2026, 1, 20, 9, 0))
        blockmap(exe)
        feed(runners / "latest.yml", "1.8.6", [exe], "2026-01-20T09:01:00.000Z")
        make.unpacked(runners, OLD_ADDRESS, [OLD])
        make.mac(runners, "1.8.6", "x64")
        feed(runners / "latest-mac.yml", "1.8.6", [make.mac(runners, "1.8.6", "arm64")], "2026-01-20T09:12:00.000Z")

    index = {
        folder.name: sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())
        for folder in sorted(OUT.iterdir())
    }
    (OUT / "index.json").write_text(json.dumps(index, indent=2) + "\n")


if __name__ == "__main__":
    main()
