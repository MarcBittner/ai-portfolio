"""Policy and pipeline files a team would commit."""

from . import signing
from .release import BUILDER


def kyverno(mode: str) -> str:
    key = "\n".join("                      " + line for line in signing.public_pem().strip().splitlines())
    action = "Enforce" if mode == "enforce" else "Audit"
    return f"""apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: require-signed-release
spec:
  validationFailureAction: {action}
  webhookTimeoutSeconds: 30
  rules:
    - name: verify-signature-and-provenance
      match:
        any:
          - resources:
              kinds: [Pod]
      verifyImages:
        - imageReferences: ["registry.example.internal/*"]
          attestors:
            - entries:
                - keys:
                    publicKeys: |-
{key}
          attestations:
            - type: https://slsa.dev/provenance/v1
              conditions:
                - all:
                    - key: "{{{{ runDetails.builder.id }}}}"
                      operator: Equals
                      value: {BUILDER}
    - name: run-as-non-root
      match:
        any:
          - resources:
              kinds: [Pod]
      validate:
        message: Pods must run as non-root.
        pattern:
          spec:
            securityContext:
              runAsNonRoot: true
"""


def pipeline(platform: str) -> str:
    if platform == "GitLab":
        return """release:
  id_tokens:
    SIGSTORE_ID_TOKEN:
      aud: sigstore
  script:
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA"
    - DIGEST=$(docker inspect --format='{{index .RepoDigests 0}}' "$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA")
    - syft "$DIGEST" -o cyclonedx-json > sbom.json
    - cosign sign --yes "$DIGEST"
    - cosign attest --yes --type cyclonedx --predicate sbom.json "$DIGEST"
  rules:
    - if: $CI_COMMIT_REF_PROTECTED == "true"
"""
    return """name: release
on:
  push:
    branches: [main]
permissions:
  contents: read
  packages: write
  id-token: write
  attestations: write
jobs:
  release:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - id: push
        uses: docker/build-push-action@v6
        with:
          push: true
          tags: ghcr.io/${{ github.repository }}:${{ github.sha }}
      - uses: anchore/sbom-action@v0
        with:
          image: ghcr.io/${{ github.repository }}@${{ steps.push.outputs.digest }}
          format: cyclonedx-json
          output-file: sbom.json
      - uses: sigstore/cosign-installer@v3
      - run: |
          IMAGE=ghcr.io/${{ github.repository }}@${{ steps.push.outputs.digest }}
          cosign sign --yes "$IMAGE"
          cosign attest --yes --type cyclonedx --predicate sbom.json "$IMAGE"
      - uses: actions/attest-build-provenance@v2
        with:
          subject-name: ghcr.io/${{ github.repository }}
          subject-digest: ${{ steps.push.outputs.digest }}
"""
