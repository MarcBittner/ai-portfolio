# form-platform-vuln-fix-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://form-platform-vuln-fix-desk-demo.tanglement.dev

![triage queue and a failing attack against the current code](docs/screenshot.png)

A security engineer on a forms and eSignature service has four serious weaknesses open and has to get each one fixed and reviewed. This desk runs the attack against the current code, shows the change as a diff and only lets it merge when the attack is blocked and normal use still works. The two tenants are invented.

## Try it
1. In **1. Triage queue** press **Work it** on **VULN-104**. Two forged callbacks mark a document as signed and show **FAIL**.
2. Press **Quick patch**, type a **Reviewer name** and press **Approve**. The change is refused because a made-up signature still works.
3. Press **Proposed fix**, then **Approve**. Both attacks are blocked and the result reads **approved, ready to merge**.
4. In **3. Security tooling** choose **SEC001** and **esign**, type a **Reason**, press **Add suppression**. The finding is marked suppressed.
5. Untick **NET001** and press **Scan and score**. The score on the labelled snippets drops and one weakness is now missed.

## Why it is built this way
- The quick patch is included on purpose: it looks reasonable and is still exploitable.
- The merge gate runs attacks and legitimate requests, so a fix that breaks normal use also fails.
- Turning a scanner rule off cannot open the gate, and a suppression needs a reason and expires within 90 days.

## Technical details
- Python 3.11, FastAPI, SQLite in memory, one static page. Nothing is stored between requests.
- `before/`, `quick/` and `after/` hold three versions of each module; the diffs come from these files. `probes.py` runs the requests with fake DNS and HTTP, so nothing leaves the process. `scanner.py` is a small AST scanner.
- Tests (pytest and ruff): each finding is exploitable and then closed, the gate, suppressions, the score and the review.
- Not included: sign-in, a commercial scanner, cloud controls. The scanner has one known false alarm on its labelled set.

```sh
docker build -t form-platform-vuln-fix-desk . && docker run -p 8080:8080 form-platform-vuln-fix-desk
```
