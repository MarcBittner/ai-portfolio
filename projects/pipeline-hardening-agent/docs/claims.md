# Claims, for the reviewer

- "A gate checks a model's edit before it lands." | internal/harden/agent.go:119 | go test ./...; bad edits on the local page
- "It refuses, for example, a changed trigger or a step that swaps its action." | internal/harden/gate.go:95 | eval: swapped action and deleted step refused; trigger check read
- "A rejected model answer gets one more try." | internal/harden/agent.go:145 | read the loop, two attempts; no model was run
- "After two rejections, or when the model is unreachable, a rule fix is tried." | internal/harden/agent.go:168 | read; rules-only run on the three samples
- "Rule fixes pin actions from a reviewed list." | internal/harden/agent.go:272 | harden on the samples: listed tags pinned, example/coding-agent left
- "The list holds seven actions with their commit ids, and when a step changes its action version, the gate accepts only the listed id." | internal/harden/scan.go:39 | eval "invented-sha" refused
- "It refuses a last image that is not distroless or scratch." | internal/harden/gate.go:293 | POST /api/gate: alpine refused, COPY secrets refused
- "The Dockerfile gate is narrower than a build." | internal/harden/gate.go:255 | read; added ENV and swapped build image passed
- "Six invented repositories, ordered by what the rule fixes can finish alone, then by risk times weekly runs" | internal/harden/samples.go:78 | GET /api/fleet
- "The server refuses one over 8,000 bytes." | internal/server/server.go:64 | 8001 characters: 400
- "`/api/harden` works on four files at a time and refuses a file over 8,000 bytes." | internal/server/server.go:22 | read
- "Needs Go 1.22 or newer." | go.mod:3 | go test on 1.22.2: ok

## Not run

- No model gateway was run, so the model path was read in the code only.
- The Docker image was not built.

## Pictures

None. The project is listed in scripts/not-live-demos.txt (taken down 2026-12-20), so the README has no live address and no picture, and check.py reports that.

## Unsure

- None.
