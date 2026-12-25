# Claims

- "A release is judged on stuck orders as well as errors and latency." | src/releaseguard/release.py:27 | Stalled version with Canary in a browser: rolled back on stuck orders alone.
- "A step fails if any of the three is over its limit." | src/releaseguard/release.py:52 | Ran each fault with release.run; each rolled back on its one figure.
- "The same fault now reaches 60 orders." | src/releaseguard/release.py:19 | Pressed Run release with Blue-green: 60 orders on the faulty version.
- "A hand edit blocks the release of the service it touches." | src/releaseguard/release.py:37 | Report delivery refused while its edit stood; scheduling released.
- "A resource added by hand, outside the plan, is not detected." | src/releaseguard/drift.py:65 | Added a security group to a copy of the running state: compare returned an empty list.
- "Drift blocks a release; the compliance rules on their own do not." | src/releaseguard/release.py:38 | Read run(): only drift findings block; policy results are not consulted.
- "The command line version exits with an error when the first file fails a rule, or when a second file changes or deletes one of its resources." | src/releaseguard/cli.py:17 | test_cli_exit_codes; ran on plan.json: exit 0.
- "The report storage encryption rule checks that a setting exists, not which key it uses." | src/releaseguard/policy.py:23 | Changed the algorithm to AES256 in a copy: rule still passed.
- "so an opening to all IPv6 addresses passes it" | src/releaseguard/policy.py:8 | Read the code: only cidr_blocks with 0.0.0.0/0 is checked.
- "A canary sends fewer orders to a bad version before rolling it back." | src/releaseguard/release.py:19 | Stalled: canary steps of 3 and 15 orders, blue-green 60.
- "With stuck orders it sends 18 orders to the new version, where blue-green sends 60." | src/releaseguard/release.py:50 | Added the orders column of the step table: 3 + 15 against 0 + 60.
- "A latency fault is scripted to show at 50%, so canary sends 48." | src/releaseguard/release.py:18 | release.run latency canary: steps of 3, 15 and 30 orders.
- "The summary counts 15 orders on the faulty version; the table also shows 3 sent at 5%, before the fault showed." | src/releaseguard/release.py:53 | Pressed Run release: table rows of 3 and 15, summary says 15.

## Not run

- All Try it steps on the live address: this network refuses the host. Run on a local server with a headless browser.
- Terraform itself: the saved plan was read, not rebuilt.

## Pictures

Pending. A script adds them.

## Unsure

None.
