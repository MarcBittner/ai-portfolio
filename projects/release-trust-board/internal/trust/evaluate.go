package trust

import (
	"errors"
	"fmt"
	"math"
	"slices"
	"strings"
	"time"
)

const (
	Ship   = "ship"
	Canary = "canary"
	Hold   = "hold"

	Uptime = "uptime"
	Supply = "supply"
	Agent  = "agent"
)

type Exception struct {
	Finding  string `json:"finding"`
	Approver string `json:"approver"`
	Reason   string `json:"reason"`
	Days     int    `json:"days"`
}

type Request struct {
	Release    string      `json:"release"`
	Fixes      []string    `json:"fixes"`
	Exceptions []Exception `json:"exceptions"`
}

type Finding struct {
	ID       string     `json:"id"`
	Area     string     `json:"area"`
	Level    string     `json:"level"`
	Title    string     `json:"title"`
	Detail   string     `json:"detail"`
	Fix      string     `json:"fix,omitempty"`
	FixLabel string     `json:"fixLabel,omitempty"`
	Waived   *Exception `json:"waived,omitempty"`
}

type Budget struct {
	Target    float64 `json:"target"`
	Allowed   float64 `json:"allowedMinutes"`
	Used      float64 `json:"usedMinutes"`
	Remaining float64 `json:"remainingPercent"`
	BurnRate  float64 `json:"burnRate"`
}

type Result struct {
	ID        string            `json:"id"`
	Version   string            `json:"version"`
	Service   string            `json:"service"`
	Promise   string            `json:"promise"`
	Summary   string            `json:"summary"`
	Customers []string          `json:"customers"`
	Budget    Budget            `json:"budget"`
	Changes   []Component       `json:"changes"`
	Areas     map[string]string `json:"areas"`
	Verdict   string            `json:"verdict"`
	Findings  []Finding         `json:"findings"`
	Record    string            `json:"record"`
}

const MaxExceptionDays = 30

var rank = map[string]int{Ship: 0, Canary: 1, Hold: 2}

func ErrorBudget(s Service) Budget {
	allowed := WindowMinutes * (100 - s.Target) / 100
	return Budget{
		Target:    s.Target,
		Allowed:   round(allowed),
		Used:      s.BadMin,
		Remaining: round((allowed - s.BadMin) / allowed * 100),
		BurnRate:  round(s.LastHour / 60 / ((100 - s.Target) / 100)),
	}
}

func round(f float64) float64 { return math.Round(f*10) / 10 }

type Engine struct {
	signer Signer
	now    func() time.Time
}

func NewEngine(s Signer, now func() time.Time) Engine { return Engine{signer: s, now: now} }

func find(id string) (Release, bool) {
	for _, r := range Releases() {
		if r.ID == id {
			return r, true
		}
	}
	return Release{}, false
}

func (e Engine) Evaluate(q Request) (Result, error) {
	r, ok := find(q.Release)
	if !ok {
		return Result{}, errors.New("unknown release")
	}
	has := func(f string) bool { return slices.Contains(q.Fixes, f) }
	for i, c := range r.Components {
		for _, v := range Vulns {
			if c.Name == v.Package && c.Version == v.Affected && has("upgrade:"+v.Package) {
				r.Components[i] = Component{Name: c.Name, Version: v.Fixed, Previous: c.Previous}
			}
		}
	}
	builder := r.Builder
	if has("rebuild") {
		builder = TrustedBuilder
	}
	att := e.signer.Attest(r, builder)
	artifact := Artifact(r)
	if has("tamper") {
		artifact = append(artifact, []byte("one extra line added after the build")...)
	}

	svc := Services[r.Service]
	b := ErrorBudget(svc)
	var fs []Finding
	add := func(f Finding) { fs = append(fs, f) }

	switch {
	case b.Remaining <= 0 || b.BurnRate >= 14.4:
		if has("reliability") || r.Reliability {
			add(Finding{ID: "budget", Area: Uptime, Level: Canary, Title: "Budget is spent, and this is marked as a reliability fix",
				Detail: "It may go to a small group of customers first."})
		} else {
			add(Finding{ID: "budget", Area: Uptime, Level: Hold, Title: "Feature releases are frozen for this service",
				Detail: fmt.Sprintf("%.1f of %.1f allowed bad minutes are used this month, and the last hour is burning at %.1f times the sustainable rate. Only reliability fixes go out.", b.Used, b.Allowed, b.BurnRate),
				Fix:    "reliability", FixLabel: "This is a reliability fix"})
		}
	case b.Remaining < 25:
		add(Finding{ID: "budget", Area: Uptime, Level: Canary, Title: "Less than a quarter of the error budget is left",
			Detail: "Release to a small group of customers first."})
	}

	for _, p := range Verify(e.signer.Pub, att, artifact) {
		id := "provenance"
		f := Finding{ID: id, Area: Supply, Level: Hold, Title: "Build provenance check failed", Detail: p}
		if strings.HasPrefix(p, "It was built") {
			f.ID, f.Fix, f.FixLabel = "builder", "rebuild", "Rebuild on the trusted builder"
		} else {
			f.ID = "digest"
		}
		add(f)
	}
	for _, c := range r.Components {
		for _, v := range Vulns {
			if c.Name != v.Package || c.Version != v.Affected {
				continue
			}
			left := RemediationDays[v.Severity] - v.AgeDays
			level, when := Canary, fmt.Sprintf("%d days left to fix it", left)
			if left < 0 {
				level, when = Hold, fmt.Sprintf("%d days past the fix deadline", -left)
			}
			add(Finding{ID: v.ID, Area: Supply, Level: level,
				Title:  fmt.Sprintf("%s%s vulnerability in %s %s", strings.ToUpper(v.Severity[:1]), v.Severity[1:], c.Name, c.Version),
				Detail: fmt.Sprintf("%s: known %d days, %s. Version %s fixes it.", v.ID, v.AgeDays, when, v.Fixed),
				Fix:    "upgrade:" + v.Package, FixLabel: "Upgrade to " + v.Fixed})
		}
	}

	for _, s := range r.Servers {
		tools := slices.Clone(s.Tools)
		if has("pin:" + s.Name) {
			tools = slices.Clone(reviewedPermits)
		}
		if Fingerprint(tools) != s.Reviewed {
			var changed []string
			for _, t := range tools {
				changed = append(changed, t.Name+": "+t.Description)
			}
			add(Finding{ID: "drift:" + s.Name, Area: Agent, Level: Hold,
				Title:  "Tool server " + s.Name + " changed after security reviewed it",
				Detail: "Its tools now read: " + strings.Join(changed, " | "),
				Fix:    "pin:" + s.Name, FixLabel: "Pin to the reviewed version"})
		}
		for _, t := range tools {
			if t.Writes && !t.Approval && !has("approve:"+t.Name) {
				add(Finding{ID: "approval:" + t.Name, Area: Agent, Level: Hold,
					Title:  "The agent can run " + t.Name + " in a customer account with no human approval",
					Detail: "A tool that changes customer data needs a person to approve each call.",
					Fix:    "approve:" + t.Name, FixLabel: "Require human approval"})
			}
		}
	}
	for _, s := range r.Secrets {
		if s.TTLDays > MaxSecretDays && !has("shortlived") {
			add(Finding{ID: "secret", Area: Agent, Level: Hold,
				Title:  "Long-lived secret: " + s.Name,
				Detail: fmt.Sprintf("It stays valid for %d days. The limit is %d day.", s.TTLDays, MaxSecretDays),
				Fix:    "shortlived", FixLabel: "Issue a 1 day token"})
		}
	}

	today := e.now().UTC()
	for _, x := range q.Exceptions {
		if strings.TrimSpace(x.Approver) == "" || len(strings.TrimSpace(x.Reason)) < 10 || x.Days < 1 || x.Days > MaxExceptionDays {
			return Result{}, fmt.Errorf("an exception needs a name, a reason of at least 10 characters and 1 to %d days", MaxExceptionDays)
		}
		i := slices.IndexFunc(fs, func(f Finding) bool { return f.ID == x.Finding })
		if i < 0 {
			continue
		}
		if !Waivable(fs[i].ID) {
			return Result{}, errors.New("a build that fails provenance cannot be excepted")
		}
		x := x
		fs[i].Waived = &x
	}

	areas := map[string]string{Uptime: Ship, Supply: Ship, Agent: Ship}
	verdict := Ship
	for _, f := range fs {
		level := f.Level
		if f.Waived != nil {
			level = Canary
		}
		if rank[level] > rank[areas[f.Area]] {
			areas[f.Area] = level
		}
		if rank[level] > rank[verdict] {
			verdict = level
		}
	}
	if fs == nil {
		fs = []Finding{}
	}
	res := Result{ID: r.ID, Version: r.Version, Service: svc.Name, Promise: svc.Promise, Summary: r.Summary,
		Customers: svc.Customers, Budget: b, Changes: r.Components, Areas: areas, Verdict: verdict, Findings: fs}
	res.Record = record(res, att, Digest(artifact), today)
	return res, nil
}

// Waivable is false for provenance: nobody can sign off an unknown file.
func Waivable(id string) bool { return id != "digest" && id != "builder" }

func record(r Result, a Attestation, shipped string, today time.Time) string {
	var b strings.Builder
	fmt.Fprintf(&b, "%s %s: %s (%s)\n", r.Service, r.Version, strings.ToUpper(r.Verdict), today.Format("2006-01-02"))
	fmt.Fprintf(&b, "Customers who depend on it: %s\n", strings.Join(r.Customers, ", "))
	fmt.Fprintf(&b, "Uptime target %g%%, error budget left %.1f%%\n", r.Budget.Target, r.Budget.Remaining)
	fmt.Fprintf(&b, "Source commit %s, builder %s\nArtifact %s\n", a.Statement.Commit, a.Statement.Builder, shipped)
	if len(r.Findings) == 0 {
		b.WriteString("No findings.\n")
	}
	for _, f := range r.Findings {
		level := f.Level
		if f.Waived != nil {
			level = "excepted"
		}
		fmt.Fprintf(&b, "- [%s] %s\n", level, f.Title)
		if x := f.Waived; x != nil {
			fmt.Fprintf(&b, "  exception by %s until %s: %s\n", x.Approver, today.AddDate(0, 0, x.Days).Format("2006-01-02"), x.Reason)
		}
	}
	return b.String()
}

func (e Engine) Board() []Result {
	var out []Result
	for _, r := range Releases() {
		res, _ := e.Evaluate(Request{Release: r.ID})
		out = append(out, res)
	}
	return out
}
