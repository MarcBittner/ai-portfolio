// Package fleet holds the made-up single-tenant fleet and every judgement about it.
// The model never decides anything: drift, burn, cause and action are computed here.
package fleet

import (
	"fmt"
	"sort"
	"strings"
)

type Release struct {
	Version string `json:"version"`
	Chart   string `json:"chart"`
}

var Rings = map[string]Release{
	"canary":    {"6.12.0", "6.12.0"},
	"general":   {"6.11.2", "6.11.2"},
	"regulated": {"6.11.2", "6.11.2"},
}

type Instance struct {
	Name       string            `json:"name"`
	Region     string            `json:"region"`
	Ring       string            `json:"ring"`
	Version    string            `json:"version"`
	Chart      string            `json:"chart"`
	SLA        float64           `json:"sla"`
	BadMinutes float64           `json:"badMinutes30d"`
	Err1h      float64           `json:"errorRatio1h"`
	Err5m      float64           `json:"errorRatio5m"`
	Err6h      float64           `json:"errorRatio6h"`
	Overrides  map[string]string `json:"overrides,omitempty"`
	TFChanges  []string          `json:"terraformPlan,omitempty"`
}

type Evidence struct {
	ID     string `json:"id"`
	Source string `json:"source"`
	Text   string `json:"text"`
}

type Alert struct {
	ID       string     `json:"id"`
	Instance string     `json:"instance"`
	Title    string     `json:"title"`
	Evidence []Evidence `json:"-"`
}

type Row struct {
	Instance
	Drift      []string `json:"drift"`
	BudgetUsed float64  `json:"budgetUsedPct"`
	Burn1h     float64  `json:"burn1h"`
	Verdict    string   `json:"verdict"`
	AlertID    string   `json:"alertId,omitempty"`
}

// BudgetMinutes is the downtime a 30-day window allows at this SLA.
func BudgetMinutes(sla float64) float64 { return 30 * 24 * 60 * (1 - sla/100) }

func burn(ratio, sla float64) float64 { return ratio / (1 - sla/100) }

// Verdict applies the multiwindow burn-rate rule (Google SRE Workbook, ch. 5):
// page needs both a long and a short window over the threshold.
func Verdict(i Instance) string {
	switch {
	case burn(i.Err1h, i.SLA) >= 14.4 && burn(i.Err5m, i.SLA) >= 14.4:
		return "page"
	case burn(i.Err6h, i.SLA) >= 6 && burn(i.Err1h, i.SLA) >= 6:
		return "page"
	case burn(i.Err6h, i.SLA) >= 1 || i.BadMinutes >= BudgetMinutes(i.SLA)*0.75:
		return "ticket"
	}
	return "ok"
}

func Drift(i Instance) []string {
	want := Rings[i.Ring]
	d := []string{}
	if i.Version != want.Version {
		d = append(d, fmt.Sprintf("app %s, %s ring is on %s", i.Version, i.Ring, want.Version))
	}
	if i.Chart != want.Chart {
		d = append(d, fmt.Sprintf("Helm chart %s, expected %s", i.Chart, want.Chart))
	}
	keys := make([]string, 0, len(i.Overrides))
	for k := range i.Overrides {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	for _, k := range keys {
		d = append(d, "hand-set Helm value "+k+"="+i.Overrides[k])
	}
	for _, c := range i.TFChanges {
		d = append(d, "Terraform: "+c)
	}
	return d
}

func Board() []Row {
	rows := make([]Row, 0, len(Instances))
	for _, i := range Instances {
		r := Row{Instance: i, Drift: Drift(i), Verdict: Verdict(i),
			BudgetUsed: 100 * i.BadMinutes / BudgetMinutes(i.SLA), Burn1h: burn(i.Err1h, i.SLA)}
		for _, a := range Alerts {
			if a.Instance == i.Name {
				r.AlertID = a.ID
			}
		}
		rows = append(rows, r)
	}
	rank := map[string]int{"page": 0, "ticket": 1, "ok": 2}
	sort.SliceStable(rows, func(a, b int) bool {
		if rank[rows[a].Verdict] != rank[rows[b].Verdict] {
			return rank[rows[a].Verdict] < rank[rows[b].Verdict]
		}
		return rows[a].BudgetUsed > rows[b].BudgetUsed
	})
	return rows
}

func Find(alertID string) (Alert, Instance, bool) {
	for _, a := range Alerts {
		if a.ID != alertID {
			continue
		}
		for _, i := range Instances {
			if i.Name == a.Instance {
				return a, i, true
			}
		}
	}
	return Alert{}, Instance{}, false
}

type Check struct {
	Name    string   `json:"name"`
	Matched bool     `json:"matched"`
	Cites   []string `json:"cites,omitempty"`
}

type FirstLook struct {
	Alert    Alert      `json:"alert"`
	Verdict  string     `json:"verdict"`
	Cause    string     `json:"cause"`
	Cites    []string   `json:"cites"`
	Action   string     `json:"action"`
	Command  string     `json:"command,omitempty"`
	Checks   []Check    `json:"checks"`
	Evidence []Evidence `json:"evidence"`
}

type rule struct {
	name    string
	needs   []string
	cause   string
	action  string
	command string
}

// A rule matches only when every marker appears somewhere in the evidence.
var rules = []rule{
	{"Out of memory after a hand-set limit", []string{"OOMKilled", "memory limit"},
		"A hand-set memory limit is below what the indexer needs, so its pods are killed.",
		"Remove the override and let the chart default apply.", "helm upgrade sourcebox ./chart --reuse-values --set indexer.resources.limits.memory=null"},
	{"Database connections exhausted", []string{"too many clients", "connections at max"},
		"The database has run out of connections, so requests fail before reaching the app.",
		"Raise the connection limit through Terraform, reviewed as a pull request.", "terraform plan -target=google_sql_database_instance.primary"},
	{"Disk filling", []string{"no space left", "volume usage"},
		"The search index volume is full, so new index shards cannot be written.",
		"Grow the persistent volume; expansion is online and cannot be shrunk later.", "kubectl patch pvc index-data --patch-file grow.yaml"},
	{"Certificate expired", []string{"certificate has expired"},
		"The ingress certificate expired, so clients reject the TLS handshake.",
		"Renew the certificate and find out why auto-renewal stopped.", "kubectl cert-manager renew ingress-tls"},
}

// Investigate runs every check and names a cause only when exactly one matches.
func Investigate(a Alert, i Instance) FirstLook {
	f := FirstLook{Alert: a, Verdict: Verdict(i), Cites: []string{}, Evidence: a.Evidence}
	var hits []rule
	var hitCites [][]string
	for _, r := range rules {
		cites := []string{}
		all := true
		for _, n := range r.needs {
			found := false
			for _, e := range a.Evidence {
				if strings.Contains(e.Text, n) {
					found = true
					if !contains(cites, e.ID) {
						cites = append(cites, e.ID)
					}
				}
			}
			all = all && found
		}
		c := Check{Name: r.name, Matched: all}
		if all {
			c.Cites = cites
			hits = append(hits, r)
			hitCites = append(hitCites, cites)
		}
		f.Checks = append(f.Checks, c)
	}
	switch {
	case f.Verdict == "ok":
		f.Cause = "The error rate is back inside the SLA. No cause is being claimed."
		f.Action = "Do not page. Close the alert and keep watching."
	case len(hits) == 1:
		f.Cause, f.Action, f.Command, f.Cites = hits[0].cause, hits[0].action, hits[0].command, hitCites[0]
	default:
		f.Cause = fmt.Sprintf("%d known causes fit the evidence. The agent will not guess.", len(hits))
		f.Action = "Hand to the on-call engineer with the evidence attached."
	}
	return f
}

func contains(s []string, v string) bool {
	for _, x := range s {
		if x == v {
			return true
		}
	}
	return false
}
