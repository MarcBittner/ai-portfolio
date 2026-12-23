# copilot-oversharing-check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://copilot-oversharing-check-demo.tanglement.dev

![a sales representative asking about salary bands, with the HR salary file flagged](docs/screenshot.png)

A company wants to give its staff Microsoft 365 Copilot. Copilot answers from any file the person can already open, so an old sharing mistake can turn a salary spreadsheet into an answer for anyone who asks. This demo shows what each person would get back, lists the sharing and labelling mistakes behind it, and writes the PowerShell that would fix them. The company, people and files are invented.

## Try it

1. Keep **Ask Copilot as** on *Sam Okafor, Sales representative* and **Question** on *What are the salary bands?*. The HR salary file is listed in red: Sam should not see it.
2. Press **Fix all High**. The same question no longer reaches the file, and the status reads *Ready to pilot*.
3. Choose *Priya Raman, HR manager* in **Ask Copilot as**. She still gets the salary file, marked *Expected*.
4. Press **Generate PowerShell** to read the commands for the fixes you made, then **Download .ps1**.
5. Press **Reset tenant** to put the mistakes back.

## Why it is built this way

- It checks permissions, not prompts. Copilot respects the access a person already has, so the lasting fix is in SharePoint.
- Card and insurance numbers count only when their check digit is right, so order numbers are not reported.
- It writes a script and does not run it. An administrator should read a permission change before making it.
- Your fixes are held in your browser, so visitors cannot change what each other see.

## Technical details

- Python 3.11 and FastAPI (`/docs` for the REST API), with one plain HTML and JavaScript page.
- Retrieval is a keyword match filtered by each person's access. It stands in for Copilot's search; no language model is called.
- The script uses PnP PowerShell and leaves the tenant id and label id for you to fill in. It has not been run against a real tenant.
- Tests (pytest) cover what each person can reach, the detectors, that every finding has a command, and bad input.
- Not included: reading a live tenant through Microsoft Graph, Purview policies, Teams and OneDrive content, sign-in.

```sh
docker build -t copilot-oversharing-check . && docker run -p 8080:8080 copilot-oversharing-check
```
