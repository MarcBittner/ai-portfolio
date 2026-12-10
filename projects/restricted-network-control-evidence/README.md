# restricted-network-control-evidence

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

One service often has to run in a commercial cloud, a government cloud and a network with no way out. Then a security reviewer asks how a control actually works. This demo writes out the Kubernetes and GitOps files for all three from one app definition, checks every control against those files, and answers the question by pointing at the lines.

**Live:** https://restricted-network-control-evidence.demo.tanglement.ai (synthetic app, no sign-in)

![A proposed change blocked in the isolated environment](docs/screenshot.png)

## Try it in three minutes

1. The page opens on the **isolated** environment: deployment allowed, every control met, each with the file and line that proves it.
2. Under **Try a connection from the app**, pick *any address on the internet*: denied. Switch to **Commercial cloud** and pick the egress gateway: allowed there, and only there.
3. Press the first risky change (an agent wants to allow all outbound HTTPS to fix a timeout). The deployment is blocked, **SC-7** is not met, and the internet connection now shows as allowed.
4. Try the other three changes: a `latest` tag from a public registry, a password in the file, a wildcard role. Each breaks exactly one control.
5. Press **Ask** on any control to get the answer you would give a reviewer.

## Why it is built this way

- **Evidence comes from the files that ship.** The report reads the rendered YAML, cites line numbers and carries a hash of those exact files.
- **Environments differ in a few named ways** (registry, outbound traffic, secret store, who starts a sync). Everything else is the same code.
- **Agents may propose, checks decide.** A change that breaks a control blocks the deployment, whoever wrote it.
- **The model only words the answer.** It is shown only if it adds no new numbers, and it must say so when a control is not met.

## Run it

```bash
pip install -e ".[dev]"
pytest -q
uvicorn ncevidence.api:app --port 8080
```

Set `LLM_GATEWAY_URL` for model-worded answers; without it a template answers and the page says so.

## Technical details

- `render.py`: one app definition to Namespace (restricted pod security), Deployment, default-deny NetworkPolicies, ServiceAccount and Role, ExternalSecret and an Argo CD Application, per environment.
- `controls.py`: six checks labelled with NIST 800-53 control ids (SC-7, AC-6, SI-7, IA-5, CM-3, CP-10). An unreadable file fails closed.
- `changes.py`: the four proposed changes, and a connection test evaluated from the egress rules.
- Not included: nothing is applied to a cluster, image digests are synthetic, and six checks are a sample, not an authorization package.
