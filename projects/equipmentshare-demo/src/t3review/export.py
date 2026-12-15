"""One-page business review: commitment vs delivered, baseline, the two targets and the process change."""

from __future__ import annotations

from html import escape

from t3review import clock, metrics, seed


def build(adopted: dict) -> dict:
    org = metrics.org_view()
    rows = []
    for t in org["teams"]:
        v = metrics.team_view(t["id"])
        m = v["metrics"]
        prop = v["proposal"]["proposal"] if v["proposal"] else None
        ad = adopted.get(t["id"])
        if prop is None:
            change = "No change proposed: no stage is clearly the slowest. Keep measuring and talk to the team."
        else:
            change = metrics.FIX[prop["bottleneck"]]
            rota = (ad or {}).get("rota") or (v["recommended_rota"] or {}).get("zone")
            if prop["bottleneck"] == "review_wait" and rota:
                opt = next(o for o in v["rota_options"] if o["zone"] == rota)
                change = f"Second reviewer rota in {clock.ZONE_LABEL[rota]} working hours (replay: cycle time {opt['cycle_time_hours']}h, {opt['cycle_change_pct']}%). Also: {change}"
        rows.append({
            "team": t["id"], "name": t["name"], "cycle_time_hours": m["cycle_time_hours"], "prs_per_week": m["prs_per_week"], "deploys_per_week": m["deploys_per_week"],
            "slowest_stage": metrics.STAGE_LABEL[m["bottleneck"]] if m["bottleneck"] else "none stands out", "handoff_lost_hours": v["handoff"]["median_lost_hours"],
            "targets": prop["targets"] if prop else None, "targets_status": "adopted" if ad else ("proposed" if prop else "none"), "process_change": change,
        })
    return {"title": "T3 platform engineering: monthly business review", "window_end": org["window_end"], "on_track": org["on_track"], "total": org["total"],
            "commitments": org["commitments"], "teams": rows, "synthetic": "Synthetic data for four invented teams. No real EquipmentShare data."}


def render(data: dict) -> str:
    e = escape
    com = "".join(
        f"<tr><td>{e(c['name'])}</td><td>{e(seed.BY_ID[c['team']]['name'])}</td><td>{c['planned_pct']}%</td><td>{c['delivered_pct']}%</td>"
        f"<td class=\"{'ok' if c['on_track'] else 'no'}\">{'On track' if c['on_track'] else 'At risk'}</td></tr>" for c in data["commitments"])
    teams = ""
    for r in data["teams"]:
        tg = ", ".join(f"{metrics.METRIC_LABEL[k]}: {v}" for k, v in r["targets"].items()) if r["targets"] else "none"
        teams += (f"<tr><td><b>{e(r['name'])}</b></td><td>{r['cycle_time_hours']}h / {r['prs_per_week']} / {r['deploys_per_week']}</td><td>{e(r['slowest_stage'])}</td>"
                  f"<td>{e(tg)} <i>({r['targets_status']})</i></td><td>{e(r['process_change'])}</td></tr>")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{e(data['title'])}</title>
<style>
@page{{size:A4;margin:12mm}}body{{font:12px/1.4 system-ui,sans-serif;color:#111;margin:0 auto;max-width:190mm;padding:12px}}
h1{{font-size:18px;margin:0}}h2{{font-size:13px;margin:14px 0 4px;text-transform:uppercase;letter-spacing:.06em}}
table{{width:100%;border-collapse:collapse}}td,th{{text-align:left;border-bottom:1px solid #ccc;padding:4px 6px;vertical-align:top}}
.ok{{color:#176b2c;font-weight:700}}.no{{color:#a4161a;font-weight:700}}.note{{color:#555}}
button{{margin:8px 0;padding:6px 12px}}@media print{{button{{display:none}}}}
</style></head><body>
<h1 id="export-title">{e(data['title'])}</h1>
<p class="note">Six weeks to {e(data['window_end'])}. {e(data['synthetic'])} <b id="commit-count">{data['on_track']} of {data['total']} commitments on track.</b></p>
<button onclick="window.print()">Print</button>
<h2>Commitments: planned vs delivered</h2>
<table><tr><th>Commitment</th><th>Team</th><th>Planned</th><th>Delivered</th><th>Status</th></tr>{com}</table>
<h2>Baseline, targets and process change</h2>
<table><tr><th>Team</th><th>Cycle time / PRs a week / deploy windows a week</th><th>Slowest stage</th><th>Two targets</th><th>Process change proposed</th></tr>{teams}</table>
<p class="note">Targets are at least 20 percent better than the baseline, checked by code. The figures describe teams and are never used to rank people.</p>
</body></html>"""
