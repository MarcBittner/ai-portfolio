package main

import (
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"net/url"
	"slices"
	"strconv"
	"strings"
)

//go:embed static
var static embed.FS

var numbers = []struct {
	param, sli string
	lo, hi     float64
}{
	{"target_node", "node", 90, 99.99},
	{"target_gpu", "gpu", 90, 99.99},
	{"target_fabric", "fabric", 90, 99.99},
	{"fast_burn", "", 1, 100},
	{"slow_burn", "", 1, 100},
}

// parseDefinition reads a definition from the query string; anything left out keeps its default.
func parseDefinition(q url.Values) (Definition, error) {
	d := DefaultDefinition()
	if q.Has("signals") {
		known := allSignals()
		d.Signals = map[string]bool{}
		for _, id := range strings.Split(q.Get("signals"), ",") {
			if id == "" {
				continue
			}
			if !known[id] {
				return d, fmt.Errorf("unknown signal %q", id)
			}
			d.Signals[id] = true
		}
	}
	for _, n := range numbers {
		if !q.Has(n.param) {
			continue
		}
		v, err := strconv.ParseFloat(q.Get(n.param), 64)
		if err != nil || !(v >= n.lo && v <= n.hi) {
			return d, fmt.Errorf("%s must be a number from %v to %v", n.param, n.lo, n.hi)
		}
		switch n.param {
		case "fast_burn":
			d.FastBurn = v
		case "slow_burn":
			d.SlowBurn = v
		default:
			d.Targets[n.sli] = v
		}
	}
	return d, nil
}

func selected(d Definition) []string {
	ids := []string{}
	for _, s := range signals {
		if d.Signals[s.ID] {
			ids = append(ids, s.ID)
		}
	}
	return ids
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	enc := json.NewEncoder(w)
	enc.SetIndent("", "  ")
	_ = enc.Encode(v)
}

// Rules renders the definition as Prometheus recording and burn-rate alert rules.
func Rules(d Definition) string {
	var b strings.Builder
	b.WriteString("groups:\n")
	for _, sli := range sliNames {
		var ids []string
		for _, s := range signals {
			if s.SLI == sli.ID && d.Signals[s.ID] {
				ids = append(ids, s.ID)
			}
		}
		if len(ids) == 0 {
			continue
		}
		budget := strconv.FormatFloat(round(1-d.Targets[sli.ID]/100, 6), 'f', -1, 64)
		fmt.Fprintf(&b, "- name: slo-%s\n  rules:\n", sli.ID)
		fmt.Fprintf(&b, "  - record: sli:node_bad:max\n    labels: {sli: %s}\n    expr: max by (pool, node) (platform_signal_firing{signal=~\"%s\"})\n", sli.ID, strings.Join(ids, "|"))
		for _, w := range []string{"5m", "30m", "1h", "6h"} {
			fmt.Fprintf(&b, "  - record: sli:bad_ratio:rate%s\n    labels: {sli: %s}\n    expr: avg by (pool) (avg_over_time(sli:node_bad:max{sli=\"%s\"}[%s]))\n", w, sli.ID, sli.ID, w)
		}
		for _, a := range []struct {
			long, short string
			burn        float64
		}{{"1h", "5m", d.FastBurn}, {"6h", "30m", d.SlowBurn}} {
			fmt.Fprintf(&b, "  - alert: ErrorBudgetBurn_%s_%s\n    labels: {sli: %s, severity: page}\n    expr: sli:bad_ratio:rate%s{sli=\"%s\"} >= %v * %s and sli:bad_ratio:rate%s{sli=\"%s\"} >= %v * %s\n",
				sli.ID, a.long, sli.ID, a.long, sli.ID, a.burn, budget, a.short, sli.ID, a.burn, budget)
		}
	}
	return b.String()
}

func Metrics(r Report) string {
	var b strings.Builder
	for _, m := range []struct {
		name, help string
		value      func(SLO) float64
	}{
		{"slo_sli_ratio", "Share of node time that was good over 30 days.", func(s SLO) float64 { return s.SLIPct / 100 }},
		{"slo_target_ratio", "Objective.", func(s SLO) float64 { return s.TargetPct / 100 }},
		{"slo_error_budget_remaining_ratio", "Error budget left; negative when overspent.", func(s SLO) float64 { return s.BudgetLeftPct / 100 }},
	} {
		fmt.Fprintf(&b, "# HELP %s %s\n# TYPE %s gauge\n", m.name, m.help, m.name)
		for _, s := range r.SLOs {
			fmt.Fprintf(&b, "%s{sli=%q} %s\n", m.name, s.ID, strconv.FormatFloat(round(m.value(s), 6), 'f', -1, 64))
		}
	}
	return b.String()
}

func Handler(f Fleet) http.Handler {
	mux := http.NewServeMux()
	recommended := Recommended(f)

	withDef := func(path string, h func(http.ResponseWriter, *http.Request, Definition)) {
		mux.HandleFunc("GET "+path, func(w http.ResponseWriter, r *http.Request) {
			d, err := parseDefinition(r.URL.Query())
			if err != nil {
				writeJSON(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
				return
			}
			h(w, r, d)
		})
	}

	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]any{"status": "ok", "episodes": len(f.Episodes)})
	})
	withDef("/api/v1/reliability", func(w http.ResponseWriter, _ *http.Request, d Definition) {
		rep := Evaluate(f, d)
		writeJSON(w, 200, map[string]any{"window_days": days, "nodes": nodes, "signals_in_sli": selected(d),
			"fast_burn": d.FastBurn, "slow_burn": d.SlowBurn, "slos": rep.SLOs,
			"burn_rate_paging": rep.BurnRate, "threshold_paging": rep.Threshold})
	})
	withDef("/api/v1/slos", func(w http.ResponseWriter, _ *http.Request, d Definition) {
		writeJSON(w, 200, Evaluate(f, d).SLOs)
	})
	withDef("/api/v1/signals", func(w http.ResponseWriter, _ *http.Request, d Definition) {
		writeJSON(w, 200, map[string]any{"signals": SignalStats(f, d), "recommended": recommended})
	})
	withDef("/api/v1/alerts", func(w http.ResponseWriter, _ *http.Request, d Definition) {
		writeJSON(w, 200, Evaluate(f, d).Pages)
	})
	withDef("/api/v1/incidents", func(w http.ResponseWriter, _ *http.Request, d Definition) {
		writeJSON(w, 200, Evaluate(f, d).Incidents)
	})
	withDef("/api/v1/incidents/{id}", func(w http.ResponseWriter, r *http.Request, d Definition) {
		all := Evaluate(f, d).Incidents
		i := slices.IndexFunc(all, func(in Incident) bool { return strconv.Itoa(in.ID) == r.PathValue("id") })
		if i < 0 {
			writeJSON(w, 404, map[string]string{"error": "no such incident"})
			return
		}
		writeJSON(w, 200, map[string]any{"incident": all[i], "evidence": Evidence(f, d, all[i].Impact)})
	})
	withDef("/api/v1/rules", func(w http.ResponseWriter, _ *http.Request, d Definition) {
		w.Header().Set("Content-Type", "text/yaml; charset=utf-8")
		_, _ = w.Write([]byte(Rules(d)))
	})
	withDef("/metrics", func(w http.ResponseWriter, _ *http.Request, d Definition) {
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		_, _ = w.Write([]byte(Metrics(Evaluate(f, d))))
	})
	mux.HandleFunc("GET /openapi.json", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, openAPI()) })

	root, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux.Handle("GET /", http.FileServerFS(root))
	return mux
}

func openAPI() map[string]any {
	var params []map[string]any
	params = append(params, map[string]any{"name": "signals", "in": "query", "description": "Comma-separated signal ids that count as bad time. Default: all.", "schema": map[string]any{"type": "string"}})
	for _, n := range numbers {
		params = append(params, map[string]any{"name": n.param, "in": "query", "schema": map[string]any{"type": "number", "minimum": n.lo, "maximum": n.hi}})
	}
	paths := map[string]any{}
	for path, summary := range map[string]string{
		"/api/v1/reliability":    "Reliability state: every SLO, error budget and paging quality",
		"/api/v1/slos":           "SLOs and remaining error budget",
		"/api/v1/signals":        "Platform signals and how well each predicts user impact",
		"/api/v1/alerts":         "Burn-rate pages over the last 30 days",
		"/api/v1/incidents":      "Times users lost work",
		"/api/v1/incidents/{id}": "Signals seen on the node around one incident",
		"/api/v1/rules":          "Prometheus recording and alert rules for the definition",
		"/metrics":               "SLO state in Prometheus text format",
	} {
		p := params
		if strings.Contains(path, "{id}") {
			p = append(slices.Clone(params), map[string]any{"name": "id", "in": "path", "required": true, "schema": map[string]any{"type": "integer"}})
		}
		paths[path] = map[string]any{"get": map[string]any{"summary": summary, "parameters": p,
			"responses": map[string]any{"200": map[string]any{"description": "OK"}, "400": map[string]any{"description": "Bad definition"}}}}
	}
	return map[string]any{"openapi": "3.0.3", "info": map[string]any{"title": "GPU cloud SLO API", "version": "1"}, "paths": paths}
}
