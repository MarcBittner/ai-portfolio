"""Labelled build logs. The last three are worded to miss the pattern rules."""

LOGS = [
    ("dependency", "lock file asks for a version that was pulled", """#9 [linux/amd64 3/4] RUN pip install --require-hashes -r /app/requirements.lock
#9 4.112 ERROR: Could not find a version that satisfies the requirement impacket==0.12.9
#9 4.113 ERROR: No matching distribution found for impacket==0.12.9
#9 ERROR: process did not complete successfully: exit code: 1"""),
    ("arch", "x86 binary copied into the arm64 image", """#12 [linux/arm64 4/5] RUN /app/tools/probe --version
#12 0.231 exec /app/tools/probe: exec format error
#12 ERROR: process did not complete successfully: exit code: 255"""),
    ("base_image", "pinned base digest was garbage collected", """#3 [internal] load metadata for registry.example/base/debian-slim
#3 ERROR: registry.example/base/debian-slim@sha256:9f1c: manifest unknown
failed to solve: failed to resolve source metadata"""),
    ("disk", "runner volume full", """#14 [linux/amd64 5/5] COPY --from=builder /out /app
#14 ERROR: failed to copy files: write /var/lib/buildkit/runc/app: no space left on device"""),
    ("auth", "push token expired", """#18 pushing manifest for registry.example/engine:4.4.2
#18 ERROR: failed to push: unexpected status from HEAD request: 401 Unauthorized"""),
    ("test", "image builds, smoke test fails", """#21 [linux/amd64 smoke 1/1] RUN pytest -q /app/smoke
#21 3.870 E   AssertionError: report module returned empty output
#21 3.902 1 failed, 14 passed in 2.11s"""),
    ("dependency", "apt package renamed", """#7 [linux/amd64 2/4] RUN apt-get install -y libssl1.1
#7 1.904 E: Unable to locate package libssl1.1
#7 ERROR: process did not complete successfully: exit code: 100"""),
    ("unknown", "killed with no cause shown", """#16 [linux/arm64 4/4] RUN make modules
#16 612.4 Killed
#16 ERROR: process did not complete successfully: exit code: 137"""),
    ("disk", "full disk, worded differently", """#11 [linux/amd64 3/4] RUN tar -xzf /tmp/signatures.tgz -C /app/signatures
#11 8.120 tar: /app/signatures/db.bin: Wrote only 4096 of 10240 bytes
#11 8.121 df: overlay 100% used, 0 bytes available"""),
    ("auth", "expired credential, worded differently", """#18 pushing layers
#18 ERROR: registry said: your session token has expired, log in again"""),
    ("arch", "native module built for the wrong CPU", """#13 [linux/arm64 4/4] RUN python -c "import fastscan"
#13 0.412 ImportError: /app/fastscan.so: cannot open shared object file: ELF machine mismatch (EM_X86_64)"""),
]
