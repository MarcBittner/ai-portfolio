# cleanroom-bas-qualification-desk

A building automation system for a cleanroom suite in a biotech facility, with the engineering work around it: troubleshooting the running system, commissioning tests, a traceability matrix and change control. A control change may not run until its test protocols have passed against that exact configuration.

**Live:** https://cleanroom-bas-qualification-desk-demo.tanglement.dev. The plant is simulated and no real site or equipment is involved.

## Try this (about 3 minutes)

1. Pick **Return damper actuator stuck open** and press **Inject fault and trend 15 minutes**. Room pressure drops, alarms arrive after their delay, and the page names the likely cause with the readings that support it and a work order.
2. Pick **Room pressure transmitter drifting high**. The screen value looks fine while the room is losing pressure; the reference gauge shows it.
3. Press **Execute all protocols**. One installation and four operational tests run against the simulated controller and record what they observed.
4. Press **Remove the door interlock**. Every earlier result turns STALE. Press **Release change**: refused. Execute again: the nuisance-alarm test fails.
5. Press **Reject change**, then **Soften the pressure loop**, execute and release. The traceability matrix and hash-chained audit trail show what happened.

## Technical details

- Python 3.11, FastAPI, one vanilla JavaScript page. State is in memory per browser session.
- `plant.py`: discrete-time air handler model, two PI loops with anti-windup, BACnet-style point list (analog and binary inputs and outputs), alarm limits with a 60 s delay. It does not speak BACnet or Modbus on a network and is not a vendor platform.
- `diagnose.py`: each cause has two checks over the trend data; the page shows which were met.
- `qualify.py`: URS to functional spec to protocol links, protocols executed as code, results bound to a configuration fingerprint.
- `store.py`: change control and the audit chain. This illustrates a computer system validation flow; it is not a validated system.
- Run it: `./run.sh setup && ./run.sh serve`; tests: `./run.sh test`.
