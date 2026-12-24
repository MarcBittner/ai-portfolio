# Claims

Checked against a local build driven with Chromium and direct requests. The live address was not reachable from the network used.

- "**One policy file decides in three places.**" | server/server.go:310 | Sent the same risky deployment to the merge check and the webhook: same findings. The two table-only rules are listed in server/server.go:26. A deployment without its own identity was admitted, which is the stated limit.
- "**A signature belongs to one exact image.**" | engine/policy/standard.rego:176 | Changed one digit of a signed digest: rejected. Sent a privileged Pod, a privileged StatefulSet and a Deployment with a privileged init container: all three admitted, which is the stated limit.
- "**Admin access needs a second person.**" | server/identity.go:93 | bidder with dana: refused as the owner. With priya: issued. triage-agent with admin: refused, with deploy: issued. The approver comes from the request, which is the stated limit.
- "The owner of an identity cannot approve admin for it, and an AI agent is refused admin." | server/identity.go:90 | Same requests as above.
- "**An exception is not a pass.**" | server/server.go:291 | Granted one: still 14 of 32, 1 excepted. A reason that was too short was refused. An exception on a passing cell was refused.
- "**Each log entry carries a hash of the one before it.**" | server/server.go:135 | Read the hashing; the evidence file held the five entries of the run. No code checks the chain, which is the stated limit.
- "At the start, 14 of 32 checks pass." | server/static/index.html:42 | Read from the page after a reset.
- "Now 19 of 32 pass." | server/server.go:261 | Pressed the button. With all four teams moved, 32 of 32 pass.
- "It is blocked with two findings." | server/server.go:343 | An open admin port and a standing admin grant.
- "Runs nine controls on the files of four teams on AWS, Azure and Google Cloud" | engine/controls.go | Counted nine rows and four columns in the table.
- "A port opened by a separate rule resource, outside the security group, is not noticed." | engine/policy/standard.rego:50 | Sent an aws_security_group_rule that opens port 22 to the internet: no findings.
- "A secret under another name is missed." | engine/policy/standard.rego | Sent a deployment with a plain DB_PWD: admitted.

## Not run

- The Try it steps on the live address: the network refused it. They were run on a local build.
- The webhook in a real cluster: none was available, so its requests were sent by hand.
- The `git clone` line: the project was run from an existing checkout.
- The Docker image: no Docker daemon was available.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

Nothing.
