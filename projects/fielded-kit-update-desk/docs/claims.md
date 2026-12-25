# Claims

- "Six checks run before the drive is carried." | src/kitdesk/plan.py:67 | ran the app, opened the page: six rows, "4 of 6 checks fail for 4.0.1 to 4.2.0" on MS-02; after the four fix buttons "Ready to update 4.0.1 to 4.2.0"
- "Images already listed on the kit are left off the drive." | src/kitdesk/plan.py:33 | read carried() and deploy_script(); built deploy.sh in the app with Show deploy.sh: import and push lines only for carried images
- "The script checks file checksums first and dry-runs manifests before applying them." | src/kitdesk/bundle.py:59 | Show deploy.sh in the app; read the order of lines in deploy_script()
- "After a failed rollout the script tries to undo the deployments, not the database migration." | src/kitdesk/bundle.py:74 | read deploy_script(); not run against a cluster
- "Diagnosis uses a short list of fixed patterns." | src/kitdesk/diagnose.py:38 | pressed Diagnose after a failed Run update: "The disk on the kit is full" with the matched line

## Not run

- Download bundle (.zip), then pack.sh and deploy.sh: pack.sh needs skopeo and a registry, deploy.sh needs a cluster. The rest of Try it was walked in Chromium on a local run.
- The live address: refused by the network of this session.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

None.
