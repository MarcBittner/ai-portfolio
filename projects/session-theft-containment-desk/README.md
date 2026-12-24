# session-theft-containment-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://session-theft-containment-desk-demo.tanglement.dev

![main screen](docs/screenshot.png)

A security engineer on call finds that someone has copied a signed-in session and is using it from another machine. Ending that one session is not enough: the intruder may have added their own phone, given an app permission to read mail, or set mail to forward outside. This desk lists what they still hold, removes it only with approval, and will not close the incident until each item is confirmed gone. All accounts, events and systems are invented.

## Try it

1. Press **Reset sample data**, then **Investigate**. The table **What the attacker still holds** shows five items, each with its evidence and the permission needed to remove it. The **Investigation summary** says who wrote it.
2. Leave all five boxes ticked and press **Approve selected actions**. Each row reads **Approved**. Nothing has run.
3. Press **Run containment**. The mail system does not answer, so **Delete the forwarding rule** reads **Unknown: no reply**. Press **Close incident** here and it is refused, naming what is not confirmed.
4. Press **Check live state and retry**. The desk reads each system, sends only the mail step again, and every row reads **Confirmed gone**.
5. Press **Close incident**. The **Incident write-up** appears, including what people still have to follow up.

## Why it is built this way

- An accepted request is not proof. Every item stays open until a separate read shows it is gone, so a lost reply or a silent failure cannot close an incident.
- A retry reads first and resends only what is still there. A change that applied but lost its reply is not sent twice.
- Approval covers one exact list of actions and targets, and each write needs a permit for that action on that target. The investigation step only reads.
- A model may word the summary, but code builds the plan. A summary that cites a missing event, names an address the evidence lacks, skips an item or calls the activity harmless is thrown away. This matters because the evidence contains text written by the attacker's app.

## Technical details

- Python 3.11 and FastAPI. Plain HTML and JavaScript page. State is held in memory and shared by visitors.
- `evidence.py` holds the invented events and the detection rule. `tenant.py` stands in for the identity, mail and web gateway systems, including the lost reply. `desk.py` holds approval, retry and closing. `ai.py` checks the model.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it fails or its answer is rejected, the summary comes from rules and the screen says so.
- Tests: the detection rule and a look-alike that must not fire, the plan leaving the owner's own app alone, approval, permits, timeout, retry, a system that stays down, the model checks and the guided path.
- Not included: real vendor APIs, sign-in, a second approver, saved history, endpoint isolation.

```sh
docker build -t session-theft-containment-desk . && docker run -p 8080:8080 session-theft-containment-desk
```
