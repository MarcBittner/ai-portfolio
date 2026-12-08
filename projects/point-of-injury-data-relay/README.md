# point-of-injury-data-relay

Carries vital signs from a wounded person's wearable to a hospital record when the network is bad. Each reading is signed and linked to the one before it on the device. The device keeps alerting by itself when the link drops, queues what it captured, and sends it all when the link returns. The hub then checks every reading: a changed value, a lost stretch or a repeated batch is named, not hidden. A model writes the handoff note a receiving clinician reads, and code rejects the note if it states a number that was not measured.

**Live:** https://point-of-injury-data-relay.demo.tanglement.ai (synthetic casualties only, not a medical device).

## Try this (about 3 minutes)

1. **Run scenario** with no fault. Three casualties in a convoy; the link to the hub is down from minute 8 to minute 21. ALPHA-1 is bleeding. Its device raises the alert at minute 13; the hub only learns of it at minute 21, 7.8 minutes later. The chart shades the outage and marks both moments.
2. Set **Fault in flight** to *one queued reading altered* and run again. The hub rejects reading 60 (signature does not match), the hash chain breaks at that point, and ALPHA-1 shows "NOT verified". Try *four readings lost* (the gap is named) and *last batch sent twice* (the repeat is dropped, nothing double counted).
3. **Write handoff (S-B-A-R)** for ALPHA-1. A model phrases the four lines from computed facts. The page says which model answered; every number is checked against the facts and a note with an invented number is replaced by a plain template.
4. Change **Viewer role** to *records* and press **Show vitals as this role**: the casualty is a pseudonym, and the access log (hash-chained) records who looked. **FHIR bundle** exports the same data as standard FHIR resources with the device signature attached.
5. Read **Alert quality**: three detectors scored on 60 labelled synthetic casualties. The naive rule fires on motion spikes (0.72 false alerts per hour); requiring three readings in a row removes them but misses compensated shock (3 of 12); adding a heart-rate trend rule catches 9 of 12. The gate passes only for the last one, and the three misses are shown.

## Why it is built this way

- **The device decides, the network is optional.** Alerts are computed at the edge from its own readings; the hub is a recorder and a second opinion.
- **Code decides, the model narrates.** Alerting, signature checks and gaps are plain tested functions. The model only writes the handoff, and its output is validated.
- **Failure is shown.** Tamper, loss and duplicate delivery are one click each, and each ends in a named result.
- **Alert cost is measured like an SLO.** False alerts per casualty-hour and recall per class, with a gate, not an impression.
- **Least privilege by role.** Each role gets a field subset; one role sees only a pseudonym; every read and export is logged.

## Run locally

```bash
cd projects/point-of-injury-data-relay
./run.sh setup
./run.sh serve          # http://127.0.0.1:8047
./run.sh test
./run.sh eval gate      # exit 1 if the final detector misses the gate
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database. State (20 recent runs) is in memory. Container serves `$PORT`, `GET /health`.
- `sim.py`: seeded vitals every 15 s with Gaussian noise, motion artefacts (80% one reading, 20% two) and three classes: stable, hemorrhage (heart rate up, pressure down), compensated (heart rate plateaus 16 above baseline, pressure barely falls).
- `edge.py`: each record is `{device, seq, ts, v, prev, sig}`; `prev` is the SHA-256 of the previous record body, `sig` an HMAC-SHA-256 of that digest under a per-device key. The demo derives device keys from a fixed synthetic master key; a real device would hold an asymmetric key in secure hardware and the hub would hold only public keys.
- `hub.py`: idempotent on `(device, seq)`. Identical repeat: counted and dropped. Same sequence number, different content: quarantined. Bad signature: quarantined and kept so the next record's chain link shows the break. Gaps are ranges of missing sequence numbers from the expected count.
- `detect.py`: shock index (heart rate / systolic) at least 0.9 for 3 readings, or heart rate 15 above the median of the first 20 readings for 8 readings; 300 s refractory period.
- `evalrun.py`: 24 stable, 24 hemorrhage, 12 compensated one-hour trajectories (seeds 1000+), slope varied. Recall counts an alert at or after onset; an alert before onset or on a stable casualty is false. The naive rule's recall includes detections caused by motion spikes after onset. `eval/stored-report.json` is compared with a fresh run in the tests.
- `fhir.py`: R4 `collection` Bundle; one vital-signs-panel Observation (LOINC 85353-1) per reading with components 8867-4, 8480-6, 59408-5, 9279-1, 8310-5 in UCUM units, and a Provenance carrying the last device signature. `validate` checks required elements; it is not a full profile validator.
- `handoff.py`: facts dict, prompt through the shared gateway (`LLM_GATEWAY_URL`, 140 max tokens), then a check that every number in the reply appears in the facts. Tier label from the gateway is shown; offline is never presented as a model.
- `audit.py`: roles medic (all fields), evac (hr, sbp, spo2), records (all fields, pseudonymous subject); log entries hash-chain and `verify()` names the first broken entry.
- Limits: synthetic data from the same generator the rules were tuned on, so the numbers guard the pipeline and are not a clinical validation. No HIPAA claim: the controls are an architecture sketch on fake records.
