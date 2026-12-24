package control

import (
	"html/template"
	"time"

	"fleetgate/internal/gate"
)

type Proof struct {
	Sensor      string    `json:"sensor"`
	Customer    string    `json:"customer"`
	OldKey      string    `json:"old_key"`
	OldLastUsed time.Time `json:"old_key_last_used"`
	NewLastUsed time.Time `json:"new_key_last_used"`
	UnusedFor   string    `json:"old_key_unused_for"`
	Interval    string    `json:"check_in_interval"`
}

type ControlRef struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	Why  string `json:"what_this_record_shows"`
}

// Record is the change record of the safe order.
type Record struct {
	Title       string       `json:"title"`
	Demo        string       `json:"note"`
	Requested   string       `json:"requested_by"`
	Step1At     time.Time    `json:"new_keys_added_at"`
	CheckedAt   time.Time    `json:"gate_checked_at"`
	ScrapedAt   time.Time    `json:"metric_scraped_at"`
	RemovedAt   time.Time    `json:"old_keys_removed_at"`
	Plan        string       `json:"plan"`
	PlanSHA256  string       `json:"plan_sha256"`
	Query       string       `json:"prometheus_query"`
	Verdict     string       `json:"gate_verdict"`
	Calls       string       `json:"calls"`
	Proof       []Proof      `json:"proof"`
	Events      []Event      `json:"events"`
	AfterAt     time.Time    `json:"checked_after_at"`
	AfterSend   int          `json:"sensors_sending_after"`
	AfterGaps   int          `json:"gaps_during_the_change"`
	AfterLost   int64        `json:"records_lost"`
	Controls    []ControlRef `json:"nist_800_53_controls"`
	NotAnAudit  string       `json:"not_an_assessment"`
	eventsOfRun *Run
}

func newRecord(run *Run, who string, checked time.Time, fleet gate.Fleet, rep gate.Report, sum, calls string) *Record {
	scraped := fleet.AsOf
	r := &Record{Title: "Rename of the sending users: old keys removed", Requested: who, Step1At: run.StartedAt, CheckedAt: checked, ScrapedAt: scraped,
		RemovedAt: time.Now().UTC(), Plan: planStep2 + ".plan.json", PlanSHA256: sum, Query: lastUseQuery, Verdict: rep.Sentence, Calls: calls,
		Demo: "Invented fleet and customers. The calls went to a stand-in for the IAM key calls, not to an AWS account.", Proof: []Proof{}, eventsOfRun: run,
		Controls: []ControlRef{
			{"IA-5", "Authenticator Management", "each authenticator was changed, and the old one was removed only after its last use was known"},
			{"SC-12", "Cryptographic Key Establishment and Management", "when each key was made, taken into use and destroyed"},
			{"CM-3", "Configuration Change Control", "what was asked, what was checked, what was refused and what was done"},
		},
		NotAnAudit: "Such a record can support these controls. It is not an assessment and says nothing about compliance."}
	interval := map[string]time.Duration{}
	for _, h := range fleet.Rows {
		interval[h.Sensor] = h.CheckIn
	}
	for _, f := range rep.Findings {
		if f.Type != "aws_iam_access_key" {
			continue
		}
		for _, p := range f.Proven {
			r.Proof = append(r.Proof, Proof{Sensor: p.Sensor, Customer: p.Customer, OldKey: p.Uses, OldLastUsed: p.LastUsed, NewLastUsed: p.NewLastUsed,
				UnusedFor: scraped.Sub(p.LastUsed).Round(100 * time.Millisecond).String(), Interval: interval[p.Sensor].String()})
		}
	}
	return r
}

func (r *Record) finish(sending, gaps int, lost int64) {
	r.AfterAt, r.AfterSend, r.AfterGaps, r.AfterLost = time.Now().UTC(), sending, gaps, lost
	r.Events = append([]Event{}, r.eventsOfRun.Events...)
}

var recordPage = template.Must(template.New("record").Funcs(template.FuncMap{
	"t": func(t time.Time) string { return t.UTC().Format("2006-01-02 15:04:05.0 UTC") },
}).Parse(`<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Change record</title>
<style>body{font:15px/1.5 system-ui,sans-serif;max-width:76rem;margin:2rem auto;padding:0 1rem;color:#16202b;background:#fff}
h1{font-size:1.4rem}h2{font-size:1.05rem;margin-top:1.8rem}.box{overflow-x:auto}table{border-collapse:collapse;width:100%}
td,th{text-align:left;padding:.3rem .6rem;border-bottom:1px solid #d5dbe1;white-space:nowrap}dt{font-weight:600}dd{margin:0 0 .5rem;overflow-wrap:anywhere}</style></head><body>
<h1>Change record: {{.Title}}</h1><p>{{.Demo}}</p>
<dl><dt>Requested by</dt><dd>{{.Requested}}</dd><dt>New keys added</dt><dd>{{t .Step1At}}</dd>
<dt>Checked before the removal</dt><dd>{{t .CheckedAt}}, on the metric scraped at {{t .ScrapedAt}}</dd><dt>Verdict of the gate</dt><dd>{{.Verdict}}</dd>
<dt>Old keys removed</dt><dd>{{t .RemovedAt}}: {{.Calls}}</dd>
<dt>Checked afterwards</dt><dd>{{t .AfterAt}}: {{.AfterSend}} sensors sending, {{.AfterGaps}} gaps during the change, {{.AfterLost}} records lost</dd>
<dt>Plan</dt><dd>{{.Plan}}, SHA-256 {{.PlanSHA256}}</dd><dt>Metric</dt><dd>{{.Query}}</dd></dl>
<h2>Proof that each old key was unused</h2><div class="box"><table><tr><th>Sensor</th><th>Customer</th><th>Old key</th><th>Last use of the old key</th><th>Unused for</th><th>Check-in</th><th>Last use of the new key</th></tr>
{{range .Proof}}<tr><td>{{.Sensor}}</td><td>{{.Customer}}</td><td>{{.OldKey}}</td><td>{{t .OldLastUsed}}</td><td>{{.UnusedFor}}</td><td>{{.Interval}}</td><td>{{t .NewLastUsed}}</td></tr>{{end}}</table></div>
<h2>What happened</h2><div class="box"><table>{{range .Events}}<tr><td>{{t .At}}</td><td>{{.Text}}</td></tr>{{end}}</table></div>
<h2>NIST 800-53 controls this record can support</h2><ul>{{range .Controls}}<li>{{.ID}}, {{.Name}}: {{.Why}}</li>{{end}}</ul><p>{{.NotAnAudit}}</p>
</body></html>`))
