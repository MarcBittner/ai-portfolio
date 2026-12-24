package fleet

import (
	"fmt"
	"strings"
)

type Alert struct {
	Name     string `json:"name"`
	Severity string `json:"severity"`
	Site     string `json:"site"`
	Detail   string `json:"detail"`
	Action   string `json:"action"`
}

const (
	headroomPct = 0.05
	coolingPct  = 0.28
)

type rule struct{ name, severity, expr, action string }

var rules = []rule{
	{"SiteUnreachable", "page", "site_up == 0", "check the site uplink; jobs have been moved"},
	{"PowerShortfall", "page", "site_power_shortfall_kw > 0", "shed batch work, then check the building load"},
	{"PowerHeadroomLow", "ticket", fmt.Sprintf("site_power_headroom_kw < %.2f * site_power_limit_kw", headroomPct), "hold new placements on this site"},
	{"BatteryNearReserve", "ticket", "site_battery_kwh < 1.5 * site_battery_reserve_kwh", "let the battery recharge before the evening peak"},
	{"CoolingOverdraw", "page", fmt.Sprintf("site_cooling_kw > %.2f * site_compute_kw", coolingPct), "inspect the coolant pump and heat rejection"},
	{"NodeQuarantined", "ticket", "node_quarantined == 1", "repair the node; its gate will run again"},
}

// PrometheusRules renders the same thresholds as an alerting rule file.
func PrometheusRules() string {
	var b strings.Builder
	b.WriteString("groups:\n- name: sites\n  rules:\n")
	for _, r := range rules {
		fmt.Fprintf(&b, "  - alert: %s\n    expr: %s\n    for: 5m\n    labels:\n      severity: %s\n    annotations:\n      action: %q\n", r.name, r.expr, r.severity, r.action)
	}
	return b.String()
}

func (w *World) Alerts() []Alert {
	out := []Alert{}
	add := func(name, site, detail string) {
		for _, r := range rules {
			if r.name == name {
				out = append(out, Alert{name, r.severity, site, detail, r.action})
			}
		}
	}
	for _, s := range w.Sites {
		if s.Unreachable {
			add("SiteUnreachable", s.ID, "no heartbeat from the site agent")
			continue
		}
		busy, idle := w.load(s.ID, 0)
		r := s.step(w.Hour, s.SoCKWh, busy, idle)
		head := s.LimitKW() - r.BuildingKW - r.ComputeKW - r.CoolingKW
		if r.ShortfallKW > 0.05 {
			add("PowerShortfall", s.ID, fmt.Sprintf("%.0f kW over the limit with the battery at its reserve or rate limit", r.ShortfallKW))
		} else if head < headroomPct*s.LimitKW() {
			detail := fmt.Sprintf("%.0f kW left under the %.0f kW limit", head, s.LimitKW())
			if head < 0 {
				detail = fmt.Sprintf("%.0f kW over the %.0f kW limit, carried by the battery", -head, s.LimitKW())
			}
			add("PowerHeadroomLow", s.ID, detail)
		}
		if s.SoCKWh < 1.5*s.ReserveKWh() {
			add("BatteryNearReserve", s.ID, fmt.Sprintf("%.0f kWh, reserve %.0f kWh", s.SoCKWh, s.ReserveKWh()))
		}
		if r.CoolingKW > coolingPct*r.ComputeKW {
			add("CoolingOverdraw", s.ID, fmt.Sprintf("%.1f kW of cooling for %.1f kW of compute", r.CoolingKW, r.ComputeKW))
		}
	}
	for _, n := range w.Nodes {
		if n.Quarantined {
			add("NodeQuarantined", n.Site, n.ID+": "+n.Fault)
		}
	}
	return out
}

// Metrics renders the current readings in the Prometheus text format.
func (w *World) Metrics() string {
	var b strings.Builder
	for _, s := range w.Sites {
		busy, idle := w.load(s.ID, 0)
		r := s.step(w.Hour, s.SoCKWh, busy, idle)
		up := 1
		if s.Unreachable {
			up = 0
		}
		for _, m := range []struct {
			name string
			v    float64
		}{
			{"site_up", float64(up)},
			{"site_power_limit_kw", s.LimitKW()},
			{"site_power_headroom_kw", s.LimitKW() - r.BuildingKW - r.ComputeKW - r.CoolingKW},
			{"site_power_shortfall_kw", r.ShortfallKW},
			{"site_compute_kw", r.ComputeKW},
			{"site_cooling_kw", r.CoolingKW},
			{"site_battery_kwh", s.SoCKWh},
			{"site_battery_reserve_kwh", s.ReserveKWh()},
		} {
			fmt.Fprintf(&b, "%s{site=%q} %.2f\n", m.name, s.ID, m.v)
		}
	}
	for _, n := range w.Nodes {
		q := 0
		if n.Quarantined {
			q = 1
		}
		fmt.Fprintf(&b, "node_quarantined{site=%q,node=%q} %d\n", n.Site, n.ID, q)
	}
	return b.String()
}
