# Fielded Kit Update Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fielded-kit-update-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An engineer has to update software on a server or laptop that has no internet. Whatever is
missing from the transfer drive cannot be downloaded on site. This demo checks the kit first,
builds the files to carry, rehearses the update and helps read the errors.

**Live demo: [fielded-kit-update-desk-demo.tanglement.dev](https://fielded-kit-update-desk-demo.tanglement.dev)**

The kits and the image sizes are invented. The update run is a simulation.

![The preflight checks for a mobile server, with a fix button beside failing ones](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fielded-kit-update-desk/docs/main.webp)

## Try it

1. The page opens on the mobile server MS-02 with four of six checks failing.
2. Press **Run update**. The simulated run stops with a full disk. Press **Diagnose** to see the cause and a command to try.
3. Press **Remove 3.8.0 images from the kit**, **Point every image at the kit registry**, **Move the autoscaler to autoscaling/v2** and **Add the 4.1 database migration**. The page reads "Ready to update 4.0.1 to 4.2.0".
4. Press **Run update** again, then **Show deploy.sh** or **Download bundle (.zip)**.
5. Type a name of up to 80 characters in **Technician** and press **Write record** to get a maintenance record of the rehearsal.

## What it does

| Part | What it does |
|---|---|
| Pick the kit | Chooses a mobile server, a demo laptop or a customer cluster |
| Preflight before you carry the drive | Checks drive space, kit disk, processor, image source, Kubernetes API version and upgrade path |
| Transfer bundle | Lists images to carry and writes scripts and manifests |
| Rehearse the update | Plays the update from the kit's stored facts |
| Troubleshoot | Matches pasted output to likely causes |
| Maintenance record | Writes a plain-text record with a signature line |

## Why it is built this way

- **Six checks run before the drive is carried.** A problem found on site can mean another trip. The checks use stored facts about three invented kits, not a scan of a real machine.
- **Images already listed on the kit are left off the drive.** The deploy script does not push them either, even when a manifest now points at the kit registry.
- **The script checks file checksums first and dry-runs manifests before applying them.** Images are loaded before that dry run. After a failed rollout the script tries to undo the deployments, not the database migration.
- **Diagnosis uses a short list of fixed patterns.** It quotes up to 240 characters of the matched line. Pasted text is limited to 20,000 characters. A match is a likely cause, not a proven one.

![The rehearsed update log after the fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fielded-kit-update-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> P[Preflight checks]
  P --> F[Bundle writer]
  P --> R[Rehearsal]
  R --> M[Maintenance record]
  A --> D[Pattern diagnosis]
  F --> Z[Zip with scripts and manifests]
```

## Stack

| Layer | Choice |
|---|---|
| Server | FastAPI, Pydantic, Uvicorn, PyYAML |
| Page | One HTML file with its script inline |
| State | No database |
| Tests | pytest |
| Container | Dockerfile that runs as a non-root user |

## Run it

Needs Python 3.11 or newer. The tests also need `bash` and `sha256sum`.

```bash
cd projects/fielded-kit-update-desk
pip install -e ".[dev]"
pytest -q
uvicorn kitdesk.api:app --port 8080
```

## Technical details

- **Bundle:** Kubernetes manifests, `pack.sh` for the connected side (uses skopeo), `deploy.sh` for the kit (uses ctr and kubectl), an image list, checksums and, when that fix is chosen, the migration SQL.
- **The disk fix is arithmetic only.** It adds the size of old images to the free space. `deploy.sh` does not remove them.
- **Disk need:** the plan counts each carried image twice.
- **Record:** it reports the result of the rehearsal, so COMPLETE does not show that a real machine was updated.
- **Not included:** real image files, a real cluster and sign-in.
- **App endpoints:** `GET /`, `GET /health`, `GET /api/kits` and `POST` to `/api/plan`, `/api/bundle`, `/api/script`, `/api/run`, `/api/record` and `/api/diagnose`. API docs are at `/docs`.
