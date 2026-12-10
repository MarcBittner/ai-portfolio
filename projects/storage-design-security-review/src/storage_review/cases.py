"""Labelled cases. The label is the set of flaws a reviewer marked when writing the text.

CORE gates the build. HELD_OUT uses wording the rules were not written against; it is reported,
not gated, so the page shows where a pattern reader falls short.
"""

from __future__ import annotations

CORE: list[tuple[str, str, set[str]]] = [
    ("open-upload", "Anyone can upload a file. There is a size limit of 10 MB.", {"WRITE-AUTH"}),
    ("signed-no-cap", "Clients send a signed upload with a nonce. Files of any size are accepted.", {"QUOTA"}),
    ("all-good-upload", "Each upload is signed by the client, carries an expiry, and must pass a rate limit.", set()),
    ("blind-read", "The reader fetches the blob from a node and trusts the node.", {"READ-VERIFY"}),
    ("checked-read", "The reader fetches slivers and verifies them against the commitment.", set()),
    ("read-silent", "Readers download blobs from the nearest region.", {"READ-VERIFY"}),
    ("one-ack", "Slivers go to storage nodes and success is returned as soon as one answers.", {"ACK-QUORUM"}),
    ("quorum-ack", "Slivers go to storage nodes; certification needs a 2f+1 quorum.", set()),
    ("replay", "Requests are signed with a reusable token.", {"REPLAY"}),
    ("expiring", "Requests carry a signature with an expiry.", set()),
    ("delete-by-id", "A client can delete by id.", {"DELETE-AUTH"}),
    ("owner-delete", "A blob can be deleted, but only the owner can request it.", set()),
    ("private-plain", "Private records are sent in plaintext and a quorum of nodes confirms them.", {"CONFIDENTIAL"}),
    ("private-sealed", "Private records use client-side encryption.", set()),
    ("self-join", "Any node can join the committee at startup.", {"MEMBERSHIP"}),
    ("chain-committee", "The committee is read from the on-chain registry each epoch.", set()),
    ("name-cache", "An edge cache keyed by file name speeds up the site.", {"CACHE-KEY"}),
    ("hash-cache", "An edge cache keyed by content hash speeds up the site.", set()),
    ("shared-token", "Operators use a shared admin token.", {"ADMIN-SECRET"}),
    ("short-lived", "Operators receive short-lived credentials through SSO.", set()),
    ("deferred-check", "Readers fetch the blob. We will verify the hash in a later release.", {"READ-VERIFY"}),
]

HELD_OUT: list[tuple[str, str, set[str]]] = [
    ("h-public-door", "The ingest door is open to the world; whoever finds it may push objects.", {"WRITE-AUTH"}),
    ("h-trusting-read", "On download the SDK hands back whatever the peer sent.", {"READ-VERIFY"}),
    ("h-eager-ok", "We tell the caller it is saved once the fastest of the replicas replies.", {"ACK-QUORUM"}),
    ("h-bearer", "The signature on a request stays valid forever.", {"REPLAY"}),
    ("h-wipe", "Knowing an object's identifier is enough to remove the blob.", {"DELETE-AUTH"}),
    ("h-health", "Medical scans are kept as ordinary unencrypted objects.", {"CONFIDENTIAL"}),
    ("h-root", "Every operator logs in with the same password on all machines.", {"ADMIN-SECRET"}),
]
