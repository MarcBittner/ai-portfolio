# Shared Terraform module gate for AWS and Azure (TypeScript, MCP)

A platform team owns one reusable Terraform module that other teams call on two clouds. Every change to that module can break many callers. This demo shows the guard rails around such a module: one typed spec generates the Terraform for AWS and for Azure, a typed SDK and the composition that calls them; a GitLab-style pipeline checks each merge request; and an agent can drive the whole thing over MCP.

**Live:** https://multicloud-module-sdk-gate-ts.demo.tanglement.ai · All data is made up. Nothing touches a real cloud.

## Try it (about three minutes)

1. The page lists six open merge requests against a `private-store` module (an object store: an S3 bucket on AWS, a storage account on Azure). Three were written by an agent, three by people.
2. Press **Run pipeline** on "Rename store_name to name". Validate passes, the policy gate passes, and the contract job fails: the change was declared a minor release, but removing an input breaks every caller and needs a major one. The release job is skipped.
3. Press **Apply fix and re-run pipeline**. The fix declares the right bump; the pipeline is run again and is ready, with a manual release job waiting for a person.
4. Open "Default public_access to true for testing". The policy gate stops it. The fix sets the default back to false, and the re-run is the proof.
5. Open "Customer-managed key input". It has two findings: the Azure side is missing, and a new required input would break callers. The fix wires Azure and makes the input optional, which turns it into a minor release.
6. Switch between the code tabs: the generated `variables.tf` and `main.tf` per cloud, the TypeScript SDK and the composition that calls both clouds.
7. Press **Ask the agent**. It calls the module platform's MCP tools in order and writes the merge request note. The note says whether the model or the code wrote it.
8. Open "Add a retention window": a clean additive change that passes every job and stops only at the manual release.

## Why it is built this way

- A shared module is an API. A removed input, a changed default or a new required input must force a major version, and a pipeline can check that instead of a reviewer's memory.
- Policy that matters (private by default, encryption on, owner tags, the same inputs on both clouds) is code, so it fails the job rather than a comment.
- Generating both clouds from one spec keeps them from drifting apart.
- Code decides, the model writes prose. Fixes are drafted by code and judged by running the pipeline again. A model's merge request note is dropped for a code-written one if it calls a blocked change safe or leaves out the version bump.
- The same tools are exposed over MCP, so a coding assistant can do what the page does.

## Technical details

TypeScript 5, Node 22, no runtime dependencies (Node's `http`). State is in memory and resets on restart.

- `src/spec.ts`: the released module (`private-store` v1.2.0), the attribute mappings per cloud and six sample changes.
- `src/codegen.ts`: renders `variables.tf`, `main.tf` per cloud, the SDK and composition, and the `.gitlab-ci.yml`. The generated Terraform is a sketch for the demo, not a tested provider configuration.
- `src/semver.ts`: the version bump an interface change needs (removed input, changed type or default, new required input are major; a new optional input is minor).
- `src/rules.ts`: policy findings (`SEC-PUBLIC`, `SEC-ENCRYPT`, `TAGS`, `PARITY`) and the `SEMVER` contract check.
- `src/pipeline.ts`: the jobs `validate`, `policy-gate`, `contract-compat` and `release`; a failed job skips the rest, and release is manual.
- `src/fix.ts`: drafts the smallest edit that clears the findings.
- `src/mcp.ts`: an MCP server over HTTP JSON-RPC at `/mcp` (`initialize`, `tools/list`, `tools/call`) with seven tools.
- `src/agent.ts`: calls those tools in process through the same handler, then asks the model gateway (`LLM_GATEWAY_URL`) for the note and checks it.
- `test/gate.test.ts`: pipeline outcomes, every drafted fix re-checked, the MCP endpoint and the note check.

```bash
npm install
npm run typecheck && npm test
npm run build && PORT=8080 npm start
curl -s -X POST localhost:8080/mcp -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```
