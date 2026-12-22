# pump-fault-work-order-agent

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pump-fault-work-order-agent.demo.tanglement.ai

![diagnosis of a crude charge pump with sensor charts and a draft work order](docs/screenshot.png)

For the operator who gets a pump alarm on a night shift and has to decide what is wrong and what job to raise. Agents read seven days of sensor history, follow the equipment connections, pull the matching maintenance records and draft a work order for a person to approve. A plant manager sees which drafts were used and what the confirmed ones were worth. All plant data is invented.

## Try it
1. Press **Diagnose P-101A**. You see the likely cause (a blocked suction strainer), five sensor charts and a draft work order that starts the standby pump first.
2. Press **Approve work order**, then **Technician confirmed the fault**.
3. Press **Diagnose P-205B**, type a reason in **Why is it wrong?** and press **Reject**.
4. Open **Plant summary**. It shows $245,500 net value from the one confirmed job, and your rejection under **Field feedback for the product team**.
5. Choose **Example chemical plant, utilities** in **Site**, open **Alarms** and press **Diagnose P-412**. The readings do not single out a cause, so the draft asks for an inspection instead of parts. **Add a site** shows the one file that describes a plant; press **Check site pack**.

**Reset demo** clears the reviews. Everyone using the live page shares them.

## Why it is built this way
- A cause is named only when most of its expected sensor patterns are present and it is clearly ahead of the next one. A wrong confident answer sends a technician to open the wrong pump.
- Code scores the causes and writes the steps. A language model only words the handover note, and the note is shown only if every tag and number in it matches the readings. Otherwise a fixed template is shown and the screen says so.
- Value counts only after a person approves the job and a technician confirms the fault. Drafting alone is worth nothing.
- A plant is one JSON file (equipment, connections, sensors, records), so the next site needs data rather than new code.

## Technical details
- Python 3.11 and FastAPI (`/docs`), React 18 and TypeScript built with Vite, one Docker image.
- Five steps run in a fixed order: graph lookup, trend analysis over hourly readings, BM25 search over records on the pump and its neighbours, failure mode scoring, work order draft. The page lists what each one returned.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint for the handover note.
- Tests: pytest for the four alarm cases, the note check, the approval and value rules and site pack validation; Vitest for the chart scaling.
- Not included: a connection to a real historian or maintenance system, sign-in, stored data (restart clears it), and failure modes beyond the three here. The readings and the scoring rules were written together, so the tests show the pieces work and say nothing about accuracy in a real plant.

```sh
docker build -t pump-fault . && docker run -p 8080:8080 pump-fault
```
