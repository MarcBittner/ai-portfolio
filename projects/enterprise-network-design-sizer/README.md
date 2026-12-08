# enterprise-network-design-sizer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A sales engineer's first working tool for an enterprise network deal. You give it the notes from a discovery call and the floor plans. It turns the notes into requirements, risks and product feedback, each one pointing back to the note line it came from and assigned to an owner. Then it sizes the network: access points per floor, access switches that fit both the port count and the PoE budget, a pair of EVPN-VXLAN border leaf switches per site, the VLAN and VNI plan, the rendered configuration, and a quote-ready bill of materials with the assumptions written out. A set of validators checks the design before it is called ready. A language model writes the opening of the quote summary and offers a second opinion on the customer's main pain; code makes every decision.

**Live:** https://enterprise-network-design-sizer.demo.tanglement.ai. The three customers are invented, and so are the prices.

## Try it in three minutes

1. The page opens on **Cedar Point Advisory**, a 180-person office. Press **Analyze**. The notes become requirements (802.1X, a fallback for printers, guest isolation, one dashboard), risks (a hard move date, no RADIUS today) and feedback for the product team (Wi-Fi 7 in the conference rooms). Click a note number to see the line behind each item.
2. Press **Model second opinion**. The model picks the main pain from a closed list; the page shows whether it agrees with the count and which model answered.
3. Press **Generate design**. The status reads READY TO QUOTE only because every validator passed. Read the bill of materials, the per-floor sizing, the VLAN-to-VNI table and the rendered configuration.
4. Go back and pick **Bluff Street Clinics**, then **Generate design**. It is BLOCKED. Two clinics share one address range, one of them is vendor-locked, and a routed fabric would see duplicate prefixes. The page names the cause and proposes renumbering only the site that can move.
5. Press **Apply fix and regenerate**. The locked subnet is untouched, the design becomes READY and the quote summary is written.
6. Open **Eval** for the offline numbers: every planted defect is detected, with no false alarms.

## Why it is built this way

- Code decides, the model narrates. Counts, budgets, VNIs and verdicts come from small tested functions. The model's summary is shown only if every number in it is in the computed facts; its pain pick must be one of a closed list, and the page says when it disagrees.
- Nothing is ready without a validator pass, and the validator reads the rendered configuration text back, not just the plan, so a drifted VNI is caught.
- A block comes with a cause and a fix that can be applied, and the fix is checked by regenerating.
- Every requirement, risk and feedback item quotes the note it came from. Items without a matching phrase are not invented.
- The demo works with no model at all. The tests and the eval never call one.

## Run it

```
pip install -e ".[dev]"
PYTHONPATH=src uvicorn sizer.api:app --port 8080
pytest -q && ruff check src tests
PYTHONPATH=src python -m sizer.evaluate        # add --write to refresh eval-report.md
```

Set `LLM_GATEWAY_URL` to turn the model on; leave it unset for the deterministic path.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. Everything is computed per request, so there is no state to lose. Container: non-root, listens on `$PORT`, `GET /health`, 192 MB.
- **Extraction** (`discover.py`): a table of phrase rules, each with a kind (requirement, risk, feedback), an owner and a severity. A rule fires on the first note line that matches and records the line number and the matched quote. The main pain is the category with the most cited items.
- **Sizing** (`design.py`): APs per floor are the larger of coverage (square feet per AP by environment) and client capacity (2 clients per person plus handhelds); the switch model and count is the cheapest of three PoE models that covers 125% of the wired ports and keeps the PoE draw under 90% of the budget. The assumptions list is returned by `/api/assumptions` and shown on the Assumptions tab.
- **Fabric sketch:** one border leaf pair per site, L2 VNI = 10000 + 1000 x site index + VLAN, one L3 VNI per VRF (CORP, IOT, GUEST, MGMT), existing subnets kept and new ones carved from a reserved pool. The configuration is NVUE-style text for illustration; it was never run on hardware.
- **Validators:** ports, PoE, AP count, dual uplinks, VNI uniqueness plus a parse of the rendered text against the plan, overlapping subnets inside one VRF, and 802.1X with two RADIUS servers and a MAC-authentication fallback for device classes without a supplicant. PoE headroom under 15% is a warning, the rest fail. The only fix that is applied automatically is the renumbering; the others are stated.
- **Model use** (`llm.py`): calls go through a shared gateway chain (cached, hosted free models, small CPU model, offline text). The page labels the tier that answered. Summary: rejected if it contains a number not in the facts, then the template is shown. Opinion: the reply must contain a pain id.
- **Eval** (`evaluate.py`): 10 labelled note lines for extraction, 23 planted defects across the three customers (eight kinds, applicable ones only) with per-check detected and false-alarm counts, the three baseline designs, sizing against hand-calculated AP counts, and the closed fix loop. `eval-report.md` is the committed output; the gate fails the process on any miss. The planted defects test the validators, not the sizing rules: the rules are assumptions, not measurements.
- **Limits:** no site survey, no real price list, no device contacted; AP counts are a starting point for a survey, not a result.
