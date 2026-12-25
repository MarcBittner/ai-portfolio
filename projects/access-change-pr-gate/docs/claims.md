# Claims: access-change-pr-gate

- "Fixed rules give the verdict, not the model." | internal/policy/policy.go:66 | ./run.sh eval: all classes full. Live: #101 blocked with no model call.
- "A model fix is rechecked before it is marked accepted." | internal/fix/fix.go:44 | go test ./...; live fix for the deployment file was marked accepted with 3 lesser findings.
- "The admission webhook applies the same object rules." | internal/policy/admission.go:45 | Live: the sample pod was refused with POD002 and POD001.
- "Some unreadable AWS IAM policies are blocked." | internal/policy/iam.go:47 | Read the code; go test ./...
- "A grant is short and needs an approval step." | internal/jit/jit.go:261 | Live: self-approval refused, lead approval made a 2 hour grant.
- "Code refuses requests containing words such as secrets or forever." | internal/jit/jit.go:39 | Live: the over-broad ask was refused; eval JIT limits 8/8.
- "It is held in memory, keeps the newest 200 entries, and nothing checks the chain." | internal/jit/jit.go:185 | Read.
- "Critical and high findings block, medium ones ask for review." | internal/policy/policy.go:66 | Read; live verdicts.
- "Code limits the namespace, resources and verbs, caps it at eight hours, and refuses an approver whose name matches the requester's." | internal/jit/jit.go:130 | eval JIT limits; live.

## Not run
- The eight hour cap and the 200 entry trim were read, not run.
- The lint exit code 2 was read, not run.

## Pictures
Pending.

## Unsure
Nothing.
