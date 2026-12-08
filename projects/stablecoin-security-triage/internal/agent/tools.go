// Package agent holds the read-only tools, the investigation workers and the verifier.
package agent

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"sort"
	"strconv"
	"strings"
	"time"

	"triage/internal/dataset"
	"triage/internal/guard"
)

type Call struct {
	Tool string            `json:"tool"`
	Args map[string]string `json:"args"`
}

func (c Call) String() string {
	var ks []string
	for k := range c.Args {
		ks = append(ks, k)
	}
	sort.Strings(ks)
	var ps []string
	for _, k := range ks {
		ps = append(ps, k+"="+c.Args[k])
	}
	return c.Tool + "(" + strings.Join(ps, ", ") + ")"
}

var ReadTools = []string{"get_alert", "search_events", "lookup_principal", "change_record", "baseline", "ip_info", "admission_exceptions", "list_grants", "credential_status"}

func NewGuard(budget int) *guard.Guard {
	return guard.New(dataset.Load().InScope, ReadTools, budget)
}

func j(v any) string { b, _ := json.Marshal(v); return string(b) }

func Hash(s string) string { return fmt.Sprintf("%x", sha256.Sum256([]byte(s)))[:12] }

// Exec runs one call through the guard and returns its JSON output. Output is a pure function of the call.
func Exec(g *guard.Guard, d *dataset.Set, c Call) (string, error) {
	acct := c.Args["account"]
	if err := g.Check(c.Tool, acct); err != nil {
		return "", err
	}
	a := c.Args
	switch c.Tool {
	case "get_alert":
		for _, al := range d.Alerts {
			if al.ID == a["alert"] {
				return j(al), nil
			}
		}
		return j(map[string]string{"error": "no such alert"}), nil
	case "search_events":
		var out []dataset.Event
		for _, e := range d.Events {
			if e.Account == acct && (a["source"] == "" || e.Source == a["source"]) && (a["principal"] == "" || e.Principal == a["principal"]) {
				out = append(out, e)
			}
		}
		if len(out) > 20 {
			out = out[:20]
		}
		return j(out), nil
	case "lookup_principal":
		if p, ok := d.Principals[a["name"]]; ok {
			return j(p), nil
		}
		return j(map[string]string{"error": "unknown principal"}), nil
	case "change_record":
		out := []dataset.Change{}
		for _, c := range d.Changes {
			if c.Principal == a["principal"] && (a["resource"] == "" || strings.Contains(c.Resource, a["resource"]) || strings.Contains(a["resource"], c.Resource)) {
				out = append(out, c)
			}
		}
		return j(out), nil
	case "baseline":
		v, ok := d.Baseline[a["principal"]+"|"+a["metric"]]
		return j(map[string]any{"principal": a["principal"], "metric": a["metric"], "typical": v, "known": ok}), nil
	case "ip_info":
		return j(map[string]string{"ip": a["ip"], "owner": d.IPInfo[a["ip"]]}), nil
	case "admission_exceptions":
		return j(d.Exceptions), nil
	case "list_grants":
		var out []dataset.Grant
		for _, gr := range d.Grants {
			if gr.Account == acct {
				out = append(out, gr)
			}
		}
		return j(out), nil
	case "credential_status":
		return j(map[string]any{"key_id": a["key_id"], "active": d.Creds[a["key_id"]]}), nil
	}
	return "", guard.ErrUnknown
}

func covers(c dataset.Change, kind string, at string) bool {
	if !c.Approved || (kind != "" && c.Kind != kind) {
		return false
	}
	t, e1 := time.Parse(time.RFC3339, at)
	f, e2 := time.Parse(time.RFC3339, c.From)
	to, e3 := time.Parse(time.RFC3339, c.To)
	return e1 == nil && e2 == nil && e3 == nil && !t.Before(f) && !t.After(to)
}

func num(s string) float64 { v, _ := strconv.ParseFloat(s, 64); return v }
