# plant-security-readiness-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://plant-security-readiness-desk-demo.tanglement.dev

![three milestones at risk above the list of connections between zones](docs/screenshot.png)

The person who leads security for a new fuel component plant has to set the rules for how office, cloud, engineering, plant floor, safety and classified systems may connect, get the site cleared for each milestone, and tell leadership what to decide and whom to hire. This desk does those three jobs on one page. The plant, connections, dates and team are all invented.

## Try it

1. Press **Reset sample plant**. The three milestone cards each read **At risk** and name the roles that lack people.
2. In **1. Connections between zones**, find **Machine tool vendor maintenance** and press **Apply fix**. It changes to **Meets standard**.
3. In the form below the table, set **To** to **Safety systems** and press **Review connection**. A new row reads **Breaks standard**: nothing connects into safety systems.
4. In **3. Security team**, set **Governance, risk and compliance** to **1** and press Tab. **Start controlled government work** and **Classified information on site** change to **On plan**.
5. Read **4. Brief for leadership** and press **Copy brief**. It lists the decisions still needed.

## Why it is built this way

- The standard is code, so a connection gets the same answer every time and engineering can check one before building it.
- Each failed rule names the change that would pass, so security says how to do the job, not only no.
- Milestone status is worked out from connections, evidence and team size. Nobody types in a colour.
- The server keeps nothing. The page sends your changes with each request, so visitors never see each other's edits.

## Technical details

- Python 3.11 and FastAPI (`/api/catalog`, `/api/assess`, `/docs`), with a plain HTML and JavaScript page.
- `rules.py` holds the connection standard and the milestone calculation. `data.py` holds the sample plant.
- Tests cover the restricted enclave and safety rules, that every suggested fix passes for every pair of zones, milestone status, staffing and input checks.
- The NIST SP 800-171 (revision 2) numbers, NIST SP 800-82 and 10 CFR Part 95 are pointers for the reader. This is not a compliance assessment.
- A role is short when its open work in person-weeks exceeds its people times the weeks left.
- Not included: sign-in, saved history, reading real firewall rules.

```sh
pip install -e . && uvicorn plantsec.api:app --port 8080
```
