# Declared compute inspector

[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

How would an inspector know that a cluster ran only what its operator declared? This simulation lets you try one approach.

**Live demo: [declared-compute-inspector.demo.tanglement.ai](https://declared-compute-inspector.demo.tanglement.ai)**

Every job, chip and figure is made up.

## What it does

1. 8 chips over 24 hours give 192 records: declared work, filler answers, traffic between chips.
2. Capacity that declared work leaves free must be filled with work bound to the inspector's number for that hour.
3. The operator commits to all records with a Merkle root.
4. The inspector opens a sample, checks each record against the root and recomputes some filler answers.
5. The page gives the exact chance that this much looking catches the hidden job (sampling without replacement).

## Limits

- The filler is a short SHA-256 chain, not memory-hard: it sets no real bound on hardware.
- Selective disclosure, not a zero-knowledge proof.
- A commitment shows that traffic figures were not edited later, not that the logger told the truth.

## Run

    python3 server.py        # http://localhost:8080
    python3 -m unittest discover -s tests

Python 3.11, standard library only.
