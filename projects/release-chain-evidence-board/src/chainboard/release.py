"""Build a release from a repository's settings, then verify it the way an admission check would."""

from . import signing
from .data import ADVISORIES

BUILDER = "https://build.example.internal/release-runner"
SEVERE = {"critical", "high"}
TAMPERS = {
    "swap_image": "Image replaced in the registry after signing",
    "laptop_signature": "Release signed with a key on a developer laptop",
    "edit_sbom": "Vulnerable package deleted from the SBOM after signing",
}

# id, title, NIST SSDF (SP 800-218) practice, fix button label
CONTROLS = [
    ("branch_protection", "Protected release branch", "PS.1", "Require reviews and block force push"),
    ("signed_commits", "Signed commits", "PS.1", "Require signed commits"),
    ("short_lived_token", "Short-lived CI credentials", "PO.5", "Switch the job to OIDC tokens"),
    ("sbom", "SBOM matches the image", "PS.3", "Generate a CycloneDX SBOM in the build"),
    ("dependencies", "No unresolved high or critical advisory", "RV.1", "Upgrade the vulnerable packages"),
    ("signing", "Image signature verifies", "PS.2", "Sign the image in the pipeline"),
    ("provenance", "Provenance names a trusted builder", "PS.3", "Attest build provenance"),
    ("hardened_workload", "Non-root workload with network policy", "PW.9", "Harden the Kubernetes manifest"),
]


def _version(value: str) -> tuple:
    return tuple(int(part) for part in value.split("."))


def advisories_for(deps) -> list[dict]:
    found = []
    for name, version in deps:
        for advisory_id, adv in ADVISORIES.items():
            if adv["package"] == name and _version(version) < _version(adv["fixed_in"]):
                found.append({"id": advisory_id, "version": version, **adv})
    return found


def build(repo: dict, fixes: set[str], tamper: str | None) -> dict:
    settings = {**repo["settings"], **{f: True for f in fixes if f in repo["settings"]}}
    deps = list(repo["deps"])
    if "dependencies" in fixes:
        fixed = {a["package"]: a["fixed_in"] for a in ADVISORIES.values()}
        hit = {a["package"] for a in advisories_for(deps)}
        deps = [(n, fixed[n] if n in hit else v) for n, v in deps]

    name = f"registry.example.internal/{repo['name']}"
    commit = signing.digest([repo["name"], "commit"])[:40]
    image = signing.digest([repo["name"], commit, deps])
    sbom = None
    attestations = {}
    if settings["sbom"]:
        sbom = {
            "bomFormat": "CycloneDX",
            "specVersion": "1.6",
            "version": 1,
            "metadata": {"component": {"type": "container", "name": repo["name"], "version": image[:12]}},
            "components": [{"type": "library", "name": n, "version": v, "purl": f"pkg:generic/{n}@{v}"} for n, v in deps],
        }
    key = signing.LAPTOP_KEY if tamper == "laptop_signature" else signing.BUILD_KEY
    if settings["signing"]:
        attestations["signature"] = signing.envelope(name, image, "https://sigstore.dev/cosign/sign/v1", {}, key)
    if sbom:
        attestations["sbom"] = signing.envelope(name, image, "https://cyclonedx.org/bom", sbom, key)
    if settings["provenance"]:
        attestations["provenance"] = signing.envelope(
            name, image, "https://slsa.dev/provenance/v1",
            {"runDetails": {"builder": {"id": BUILDER}}, "buildDefinition": {"resolvedDependencies": [{"digest": {"gitCommit": commit}}]}},
            key,
        )

    deployed = signing.digest([image, "replaced"]) if tamper == "swap_image" else image
    if tamper == "edit_sbom" and sbom:
        flagged = {a["package"] for a in advisories_for(deps)} or {deps[-1][0]}
        sbom = {**sbom, "components": [c for c in sbom["components"] if c["name"] not in flagged]}
    return {"settings": settings, "deps": deps, "image": deployed, "commit": commit, "sbom": sbom,
            "attestations": attestations}


def _verified(release: dict, kind: str) -> tuple[dict | None, str]:
    env = release["attestations"].get(kind)
    if not env:
        return None, "Nothing was attached by the pipeline."
    statement = signing.open_envelope(env)
    if statement is None:
        return None, "Signature does not verify against the build service key."
    signed = statement["subject"][0]["digest"]["sha256"]
    if signed != release["image"]:
        return None, f"Signed image {signed[:12]} but the registry serves {release['image'][:12]}."
    return statement, ""


def verify(release: dict, exceptions: dict[str, int]) -> list[dict]:
    """exceptions maps advisory id to days left; zero or less means expired."""
    s = release["settings"]
    results = {}

    def say(control, ok, detail):
        results[control] = (ok, detail)

    say("branch_protection", s["branch_protection"],
        "Two reviews required, force push blocked." if s["branch_protection"] else "Anyone with write access can push to the release branch.")
    say("signed_commits", s["signed_commits"],
        f"Head commit {release['commit'][:10]} is signed." if s["signed_commits"] else "Unsigned commits are accepted.")
    say("short_lived_token", s["short_lived_token"],
        "Job receives a token that expires with the run." if s["short_lived_token"] else "Job uses a stored registry password with write access to every image.")

    statement, why = _verified(release, "sbom")
    if release["sbom"] is None:
        say("sbom", False, "No SBOM was generated.")
    elif statement is None:
        say("sbom", False, why)
    elif signing.digest(statement["predicate"]) != signing.digest(release["sbom"]):
        say("sbom", False, "Published SBOM differs from the one the build signed.")
    else:
        say("sbom", True, f"{len(release['sbom']['components'])} components, signed with the image.")

    open_items, accepted = [], []
    for adv in advisories_for(release["deps"]):
        if adv["severity"] not in SEVERE:
            continue
        days = exceptions.get(adv["id"], 0)
        label = f"{adv['id']} {adv['severity']} in {adv['package']} {adv['version']}"
        (accepted if days > 0 else open_items).append(label)
    if open_items:
        say("dependencies", False, "; ".join(open_items))
    elif accepted:
        say("dependencies", True, "Accepted under a time-limited exception: " + "; ".join(accepted))
    else:
        say("dependencies", True, "Dependency scan found nothing high or critical.")

    statement, why = _verified(release, "signature")
    say("signing", statement is not None, why or f"Verified for image {release['image'][:12]}.")

    statement, why = _verified(release, "provenance")
    if statement and statement["predicate"]["runDetails"]["builder"]["id"] != BUILDER:
        statement, why = None, "Built by a builder that is not on the trusted list."
    say("provenance", statement is not None, why or "Built by the release runner from the reviewed commit.")

    say("hardened_workload", s["hardened_workload"],
        "Runs as non-root, default-deny network policy." if s["hardened_workload"] else "Container runs as root and can reach any pod.")

    return [{"id": i, "title": t, "ssdf": p, "fix": f, "ok": results[i][0], "detail": results[i][1]}
            for i, t, p, f in CONTROLS]


def slsa_level(release: dict) -> int:
    """SLSA build level this evidence supports: 1 provenance exists, 2 it is signed by the build service."""
    env = release["attestations"].get("provenance")
    if not env:
        return 0
    return 2 if _verified(release, "provenance")[0] else 1
