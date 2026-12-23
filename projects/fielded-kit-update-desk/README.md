# fielded-kit-update-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fielded-kit-update-desk-demo.tanglement.dev

![preflight for a mobile server with four failing checks](docs/screenshot.png)

A deployment engineer has to update software on a mobile server, a laptop or a customer cluster that has no internet. Whatever is missing from the drive cannot be downloaded on site. This desk checks the kit first, builds the files to carry, rehearses the update and helps read the errors. The kits, the software and the figures are invented.

## Try it

1. The page opens on **Mobile server MS-02**, and reads **Not ready: 4 of 6 checks fail**.
2. Press **Run update**. It stops because the disk is full. Press **Diagnose** to see the cause and the next command.
3. Press each button in the **Fix** column, until the page reads **Ready to update 4.0.1 to 4.2.0**.
4. Press **Run update** again, then **Show deploy.sh** or **Download bundle (.zip)**.
5. Type a name in **Technician** and press **Write record** to get the maintenance record.

## Why it is built this way

- Checks run before the drive is carried, because a missing image found on site means another trip.
- Only images the kit does not already hold are carried, and each needs twice its size on disk while it loads.
- The deploy script verifies file checksums and asks the cluster to dry-run the manifests before it changes anything. A rollout that fails is rolled back.
- Diagnosis is a short list of fixed rules that quote the line they matched. It works offline and says when nothing matches.

## Technical details

- Python 3.12 and FastAPI, one plain HTML page, no database. API docs at `/docs`.
- The bundle holds Kubernetes manifests, `pack.sh` (runs on the connected side, uses skopeo), `deploy.sh` (runs on the kit, uses ctr and kubectl) and SHA-256 sums.
- Tests cover every kit: unfixed updates fail and are diagnosed, offered fixes lead to a passing update, checksums verify, both scripts parse with `bash -n`, and no manifest uses the removed API version.
- Not included: real image files, a real cluster (the update run is a simulation from the kit's facts), sign-in, or undoing a database migration.

```sh
docker build -t fielded-kit-update-desk . && docker run -p 8080:8080 fielded-kit-update-desk
```
