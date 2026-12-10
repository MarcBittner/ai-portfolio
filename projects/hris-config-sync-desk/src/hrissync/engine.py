"""Sync runner: paging, auth refresh, retries, field ownership, idempotent upserts and per-employee traces."""

import copy

from . import mapping, vendors


class Workspace:
    def __init__(self):
        self.configs = copy.deepcopy(vendors.CONFIGS)
        self.vendors = vendors.make_vendors()
        self.store: dict[str, dict] = {}
        self.owner: dict[str, dict[str, str]] = {}
        self.traces: dict[str, list[dict]] = {}
        self.held: dict[tuple[str, str], dict] = {}
        self.runs: list[dict] = []
        self.health = {name: _blank_health() for name in self.configs}
        self.config_history: list[dict] = []

    def _trace(self, eid: str, run: int, connector: str, step: str, detail: str, ok: bool = True, fields=None):
        self.traces.setdefault(eid, []).append(
            {
                "run": run,
                "connector": connector,
                "step": step,
                "detail": detail,
                "ok": ok,
                **({"fields": fields} if fields else {}),
            }
        )

    def run(self, name: str) -> dict:
        cfg = self.configs[name]
        vendor = self.vendors[cfg["vendor"]]
        vendor.start_run()
        run_no = len(self.runs) + 1
        log, waited = [], 0
        counts = {"created": 0, "updated": 0, "unchanged": 0, "held": 0}
        token = vendor.issue_token() if cfg["auth"] == "oauth2" else "api-key"
        if cfg["auth"] == "oauth2":
            log.append("POST /oauth/token -> 200, token issued")
        retry = cfg.get("retry", {"max_attempts": 3, "backoff_s": [1, 2]})
        page, status = 0, "ok"
        h = self.health[name]
        while page is not None:
            resp = None
            for attempt in range(1, retry["max_attempts"] + 1):
                h["requests"] += 1
                resp = vendor.get(page, token)
                line = f"GET page {page + 1} (attempt {attempt}) -> {resp.status}"
                if resp.status == 200:
                    log.append(f"{line}, {len(resp.records)} records")
                    break
                h["errors"] += 1
                if resp.status == 401 and cfg["auth"] == "oauth2":
                    token = vendor.issue_token()
                    log.append(f"{line} {resp.error}; refreshed token, retrying")
                elif resp.status == 429:
                    waited += resp.retry_after
                    log.append(f"{line} {resp.error}; Retry-After {resp.retry_after}s honoured")
                elif resp.status >= 500:
                    wait = retry["backoff_s"][min(attempt - 1, len(retry["backoff_s"]) - 1)]
                    waited += wait
                    log.append(f"{line} {resp.error}; backing off {wait}s")
                else:
                    log.append(f"{line} {resp.error}; not retryable")
                    break
                h["retries"] += 1
            if resp is None or resp.status != 200:
                status = "failed"
                log.append(f"page {page + 1} gave up; earlier pages kept, next run starts over (writes are idempotent)")
                break
            for rec in resp.records:
                counts[self._apply(cfg, rec, run_no)] += 1
            page = resp.next_page
        h["runs"] += 1
        h["last_status"] = status
        h["held"] = sum(1 for (c, _), _v in self.held.items() if c == name)
        for k in ("created", "updated"):
            h["written"] += counts[k]
        summary = {"run": run_no, "connector": name, "status": status, "waited_s": waited, "log": log, **counts}
        self.runs.append(summary)
        return summary

    def _apply(self, cfg: dict, rec: dict, run_no: int) -> str:
        name = cfg["name"]
        values, steps, errors = mapping.map_record(cfg, rec)
        eid = values.get("employee_id") or str(mapping.get_path(rec, mapping.sources(cfg["fields"][0])[0]))
        if not errors and eid not in self.store and not cfg.get("can_create"):
            errors = [f"employee {eid} does not exist yet and {name} is not allowed to create employees"]
        if not errors and eid not in self.store:
            missing = [f for f in mapping.REQUIRED_TO_CREATE if f not in values]
            if missing:
                errors = [f"cannot create without {', '.join(missing)}"]
        if errors:
            self.held[(name, eid)] = {
                "connector": name,
                "employee_id": eid,
                "errors": errors,
                "record": rec,
                "unmapped": mapping.unmapped_paths(cfg, rec),
                "run": run_no,
            }
            self._trace(eid, run_no, name, "held", "; ".join(errors), ok=False, fields=steps)
            return "held"
        self.held.pop((name, eid), None)
        owned = set(cfg["owns"])
        current = self.store.get(eid)
        created = current is None
        current = current or {"employee_id": eid}
        owners = self.owner.setdefault(eid, {})
        changed, skipped = {}, []
        for k, v in values.items():
            if k == "employee_id":
                continue
            if k not in owned:
                skipped.append(k)
                continue
            if current.get(k) != v:
                changed[k] = {"from": current.get(k), "to": v}
                current[k] = v
                owners[k] = name
        self.store[eid] = current
        detail = ", ".join(f"{k}: {c['from']!r} -> {c['to']!r}" for k, c in changed.items()) or "no field differs"
        if skipped:
            detail += f" (ignored {', '.join(skipped)}: not owned by {name})"
        outcome = "created" if created else ("updated" if changed else "unchanged")
        self._trace(eid, run_no, name, outcome, detail, fields=steps)
        return outcome

    def dry_run(self, name: str, cfg: dict) -> dict:
        """Map every held record of `name` and every record the vendor would send, without writing."""
        vendor = self.vendors[cfg["vendor"]]
        fixed, still, regressed = [], [], []
        for (c, eid), h in self.held.items():
            if c != name:
                continue
            _, _, errs = mapping.map_record(cfg, h["record"])
            if not errs and (eid in self.store or cfg.get("can_create")):
                fixed.append(eid)
            else:
                still.append({"employee_id": eid, "errors": errs or ["employee does not exist yet"]})
        old = self.configs[name]
        for rec in vendor.records:
            ov, _, oe = mapping.map_record(old, rec)
            nv, _, ne = mapping.map_record(cfg, rec)
            if not oe and (ne or nv != ov):
                regressed.append(ov.get("employee_id", "?"))
        return {"fixed": fixed, "still_held": still, "changed_good_records": regressed}

    def replace_config(self, name: str, cfg: dict, why: str):
        self.config_history.append({"connector": name, "before": self.configs[name], "after": cfg, "why": why})
        self.configs[name] = cfg

    def add_connector(self, cfg: dict):
        self.configs[cfg["name"]] = cfg
        self.health[cfg["name"]] = _blank_health()

    def snapshot(self) -> dict:
        employees = []
        held_ids = {}
        for c, eid in self.held:
            held_ids.setdefault(eid, []).append(c)
        for eid in sorted(set(self.store) | set(held_ids)):
            row = dict(self.store.get(eid, {"employee_id": eid}))
            row["held_by"] = held_ids.get(eid, [])
            row["owners"] = self.owner.get(eid, {})
            employees.append(row)
        return {
            "configs": self.configs,
            "employees": employees,
            "held": [{k: v for k, v in h.items() if k != "record"} | {"record": h["record"]} for h in self.held.values()],
            "runs": self.runs[-10:],
            "health": self.health,
            "config_history": self.config_history,
        }


def _blank_health() -> dict:
    return {"runs": 0, "requests": 0, "errors": 0, "retries": 0, "written": 0, "held": 0, "last_status": "never run"}
