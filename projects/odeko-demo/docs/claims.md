# Claims

- "A model fills in fields, templates write the files." | src/odeko_paved_road/parser.py:37 | read the parser; pytest 22 passed
- "The rush reads the generated files." | src/odeko_paved_road/rush.py:36 | local run: limit 3 gave 59.56, limit 10 gave 0.46
- "The same spec gives the same bytes." | src/odeko_paved_road/generate.py:1 | pytest; templates read
- "Without a model, the guided path still works." | src/odeko_paved_road/parser.py:111 | local run without a gateway: all five steps
- "The pipeline view reads the text with the rules parser even after a model was used." | src/odeko_paved_road/api.py:89 | read: parser.parse without use_model
- "With at most 3 pods the burn rate is 59.56, the page fires and prod shows Degraded." | src/odeko_paved_road/rush.py:36 | local run in a browser
- "The burn rate falls to 0.46 and nothing pages." | src/odeko_paved_road/rush.py:36 | local run in a browser
- "Press **Run restore drill** to see 16 minutes against a 20 minute target." | src/odeko_paved_road/restore.py:12 | local run; 4 + 120 / 10
- "Takes a description or one of three presets and the pod limit" | src/odeko_paved_road/presets.py:8 | page showed three presets
- "Shows 12 files and each one as a new-file diff" | src/odeko_paved_road/generate.py:327 | listed 12 files
- "4 minutes plus one minute per 10 GB of snapshot." | src/odeko_paved_road/restore.py:6 | read the constants
- "The access role names a namespace that the deployments do not use." | src/odeko_paved_road/generate.py:233 | read: role names the service namespace, Argo CD deploys to name-env

## Not run
- `pip install -e '.[dev]'` was run as installs into a fresh environment, with tests and server from the source folder.
- A model gateway was not tried.

## Pictures
pending. There is no public demo, so they need a local run.

## Unsure
none
