# Claims and what was run

- "Six of eight workspaces would take it on their next run, and each of the six would lose data or stop half way." | tests/test_release.py:45 | pytest; counted by hand from the version rules: the rules `3.2.0` and `~> 3.2.0` stay behind
- "pinning 3.2.0 again would destroy 24 objects" | tests/test_release.py:72 | pytest; by hand for the seven safe workspaces: 7 databases, 7 security groups, 7 firewall rules, 3 replicas
- "Terraform 1.17.3 planned 67 small cases, and with AWS provider 6.75.0 the eight workspaces in eight situations." | tests/test_against_terraform.py:11 | both recorders run again with the released binaries: the recorded plans came out the same
- "When copies are keyed by a caller's own input, a shared block cannot name them." | src/modulegate/release.py:249 | the sample puts 3 blocks in 2 workspaces and 2 in the module; pytest compares both steps with Terraform's plans
- "What it does not understand counts as unsafe." | tests/test_release.py:228 | pytest with seven changes outside its knowledge; tried against real Terraform first, which found gaps that were closed
- "Publish, with a hold: 4.0.0" | web/src/Verdict.test.tsx:29 | vitest, and the guided path in a browser at 1360 and 390 px
- "16 AWS resource types and their common attributes" | src/modulegate/plan.py:31 | counted the types in catalogue.json
