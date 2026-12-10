"""Fictional design docs for features of a decentralized blob store."""

from __future__ import annotations

SAMPLES: list[dict[str, str]] = [
    {"id": "upload-relay", "title": "Design 1: public upload relay", "doc": """\
Feature: an upload relay so browser apps can store files without talking to every storage node.
The relay is an open endpoint and accepts uploads of any size.
The relay splits each blob into slivers with erasure coding and sends them to the storage nodes.
The relay reports success to the client as soon as one node acknowledges.
Readers fetch the blob through an aggregator, which returns the data directly from whichever node answers first.
The aggregator keeps a cache keyed by file name.
Operators restart and drain nodes through a management endpoint protected by a shared admin token."""},
    {"id": "certified-write", "title": "Design 2: certified write path", "doc": """\
Feature: certified writes for large blobs.
The client signs each upload request, and the signature covers the epoch number and a nonce.
Storage capacity is paid for before any bytes are accepted, with a maximum blob size.
The publisher encodes the blob into slivers and sends one to each storage node.
A write is certified only after a quorum of two-thirds of storage nodes return signed acknowledgements.
Readers verify the reconstructed blob against the on-chain commitment before using it.
An aggregator caches popular blobs close to readers.
The committee for each epoch comes from the on-chain registry.
Operators use per-operator, short-lived credentials on the management endpoint."""},
    {"id": "private-share", "title": "Design 3: private file sharing", "doc": """\
Feature: share private documents through the blob store.
The client uploads the file over TLS with a signed request that never expires.
The upload service will encrypt on the server and then store the slivers on the storage nodes.
A quorum of nodes must acknowledge before the link is shown.
Capacity is paid for first and there is a size limit per file.
Users delete a share by id from the web page.
Readers download through a CDN that caches by URL.
The reader checks the blob hash against the on-chain record."""},
]
