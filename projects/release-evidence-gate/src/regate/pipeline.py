"""Reusable pipeline templates that produce the reports the gate reads."""

GATE = "PYTHONPATH=gate/src python -m regate {env} reports/*.sarif"


def steps(kind: str) -> list[tuple[str, str]]:
    out = [
        ("Secret scan", "gitleaks dir . --report-format sarif --report-path reports/gitleaks.sarif --exit-code 0"),
        ("Code scan", "semgrep scan --config p/default --sarif --output reports/semgrep.sarif"),
        ("Dependency scan", "trivy fs --scanners vuln --format sarif --output reports/trivy.sarif ."),
    ]
    if kind == "infra":
        out.append(("Infrastructure scan", "checkov -d . --soft-fail -o sarif --output-file-path reports/"))
    out.append(("Parts list", "trivy fs --format cyclonedx --output evidence/sbom.cdx.json ."))
    if kind == "infra":
        out.append(("Package", "tar -czf evidence/release.tgz --exclude=./evidence --exclude=./reports ./*.tf"))
    else:
        out.append(("Package", "git archive --format=tar.gz -o evidence/release.tgz HEAD"))
    out.append(("Sign", "cosign sign-blob --yes --key env://COSIGN_KEY --bundle evidence/release.sig.json evidence/release.tgz"))
    if kind != "infra":
        out.append(("Running-app scan", 'docker run --rm -v "$PWD/reports:/zap/wrk" ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t "$TEST_URL" -J zap.json -I'))
    return out


def render(kind: str, platform: str) -> str:
    body = [("Folders", "mkdir -p reports evidence"), *steps(kind)]
    if platform == "azure":
        lines = [
            "# Azure Pipelines template. Scanner tools must be on the agent; COSIGN_KEY comes from Key Vault; put the gate code in gate/.",
            "parameters:", "  - name: target", "    type: string", "    default: test", "    values: [test, prod]",
            "steps:",
        ]
        for name, cmd in body:
            lines += ["  - script: |", f"      {cmd}", f"    displayName: {name}"]
            if name == "Sign":
                lines += ["    env:", "      COSIGN_KEY: $(cosign-key)"]
        lines += ["  - script: |", f"      {GATE.format(env='${{ parameters.target }}')}", "    displayName: Release gate",
                  "  - publish: evidence", "    artifact: evidence", "    condition: always()"]
    else:
        lines = [
            "# GitHub Actions reusable workflow. Scanner tools must be on the runner; COSIGN_KEY is an environment secret; put the gate code in gate/.",
            "name: release-gate", "on:", "  workflow_call:", "    inputs:", "      target:", "        type: string", "        default: test",
            "permissions:", "  contents: read", "jobs:", "  gate:", "    runs-on: self-hosted", "    environment: ${{ inputs.target }}",
            "    steps:", "      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683",
        ]
        for name, cmd in body:
            lines += [f"      - name: {name}", "        run: |", f"          {cmd}"]
            if name == "Sign":
                lines += ["        env:", "          COSIGN_KEY: ${{ secrets.COSIGN_KEY }}"]
        gate = GATE.format(env='"$TARGET"')
        lines += ["      - name: Release gate", "        env:", "          TARGET: ${{ inputs.target }}", "        run: |",
                  f"          {gate}",
                  "      - uses: actions/upload-artifact@b4b15b8c7c6ac21ea08fcf65892d2ee8f75cf882", "        if: always()",
                  "        with:", "          name: evidence", "          path: evidence/"]
    return "\n".join(lines) + "\n"
