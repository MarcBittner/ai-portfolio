# Claims

- "All data, images and prices are invented." | src/chartgate/usage.py:7 | read the rates, the use figures, the chart values and the sample changes
- "IL2 passes with warnings." | src/chartgate/rules.py:19 | headless browser, hotfix change: IL2 passes with warnings, IL4 and IL5 blocked on IMG-02
- "The IL2 monthly estimate falls from $713 to $450." | src/chartgate/usage.py:11 | headless browser after the upgrade was promoted: $713, then $450 after the resize
- "Offers six sample changes as Helm values, which you can edit before checking" | src/chartgate/app.py:15 | counted the entries of CHANGES: six
- "The checks read the output of `helm template`." | src/chartgate/render.py:36 | ran the sample changes; findings followed the rendered objects
- "The app renders the chart with the base values, the level file, the level's sizing and your override, then runs 16 rules on the result." | src/chartgate/rules.py:11 | counted RULES: 16; read the helm command
- "Limit: they are themed hardening checks, not a STIG scan." | src/chartgate/rules.py:1 | read the module: no STIG rule numbers
- "A rule blocks or warns by level." | src/chartgate/rules.py:34 | overrides for each of the five rules: warned on il2, blocked on il4 and il5
- "Read-only root filesystem, image digest, mounted service account token, default-deny network policy and two replicas warn on IL2 and block on IL4 and IL5." | src/chartgate/rules.py:16 | the same five overrides through /api/check
- "The other 11 block on all three." | src/chartgate/rules.py:12 | counted the entries marked 245: 11 of 16
- "Limit: the level list is written in the code, and the screen cannot change it." | src/chartgate/rules.py:10 | read the page: no control for rules
- "A deploy to a higher level needs the override already running one level below." | src/chartgate/state.py:45 | /api/deploy: il4 before il2 text matched gave 409
- "IL4 is compared with IL2, and IL5 with IL4, and then the gate runs again." | src/chartgate/state.py:49 | promoted the upgrade in order; read deploy
- "An override that is only comments or `{}` counts as empty, and spaces at the ends are ignored. Limit: it compares the override text, not the rendered output, and a rollback skips both checks." | src/chartgate/state.py:66 | a doubled space in the same YAML gave 409; trailing newlines passed; read rollback
- "The shipped chart takes passwords by reference." | charts/gis-platform/templates/secrets.yaml:5 | rendered the shipped chart: no findings, ExternalSecret objects
- "It renders ExternalSecret objects that point at the store named for the level, and the gate rejects another store name." | src/chartgate/rules.py:62 | read SEC-02 and the test that finds azure-key-vault in il5 only
- "Limit: the plain text check looks only at variable names such as PASSWORD or TOKEN, so a value under DB_PWD passes." | src/chartgate/rules.py:5 | /api/check: DB_PWD gave no finding, DB_PASSWORD gave SEC-01
- "The container image downloads Helm 3.16.4 and checks its checksum." | get-helm.sh:4 | read the script
- "Limits: the override is turned down above 4000 characters, with YAML anchors or aliases, or when it parses to something other than a mapping or nothing." | src/chartgate/render.py:18 | /api/check returned 422 for each
- "Some odd values, such as a replica count that is not a number, get a server error." | src/chartgate/rules.py:54 | replicas abc gave 500
- "Suggested sizing is that use plus 30 percent, rounded up." | src/chartgate/usage.py:46 | read profile
- "Lists the newest 30 releases, resizes and rollbacks since the last reset" | src/chartgate/state.py:39 | a reader made 33 deploys: 30 entries kept
- "The container checks cover Deployments, StatefulSets and DaemonSets, and do not read init containers." | src/chartgate/rules.py:8 | a reader added a ReplicaSet through the override: no findings for it
- "An override that is only comments or `{}` counts as empty, and spaces at the ends are ignored." | src/chartgate/render.py:30 | a reader deployed a comment and {} to IL4 over the baseline: 200

## Not run

- The live address: this session's network refuses the host. Try it was walked against a local server with Helm 3.16.4.
- The container build and get-helm.sh: get.helm.sh is refused here. Helm was built from source at the same version.

## Pictures

- pending

## Unsure

- none
