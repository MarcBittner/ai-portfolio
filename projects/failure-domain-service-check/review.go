package main

import (
	"fmt"
	"math"
	"regexp"
	"strings"
)

type Spec struct {
	Name     string  `json:"name"`
	Cloud    string  `json:"cloud"`
	Replicas int     `json:"replicas"`
	Zones    int     `json:"zones"`
	Peak     int     `json:"peak"`
	PerPod   int     `json:"per_replica"`
	Database string  `json:"database"`
	Rollout  string  `json:"rollout"`
	SLO      float64 `json:"slo"`
	Access   string  `json:"access"`
}

var Sample = Spec{"visit-reminder-api", "aws", 3, 1, 400, 150, "single", "all", 99.9, "s3:*"}

// Failure rates and durations are invented for the demo.
const (
	monthMin     = 30 * 24 * 60
	zoneRate     = 0.05
	zoneMin      = 60.0
	releaseRate  = 1.0
	releaseAll   = 45.0
	releaseTried = 0.5 // ten minutes on 5% of traffic
	dbRate       = 0.1
	dbSingle     = 45.0
	dbFailover   = 2.0
	podRate      = 1.0
	podMin       = 5.0
)

var (
	nameRE   = regexp.MustCompile(`^[a-z][a-z0-9-]{1,28}[a-z0-9]$`)
	accessRE = regexp.MustCompile(`^(\*|[a-z0-9]+[:.][A-Za-z0-9.*]+)$`)
	targets  = []float64{99, 99.5, 99.9, 99.95, 99.99}
)

func (s Spec) permissions() []string {
	var out []string
	for _, p := range strings.Split(s.Access, ",") {
		if p = strings.TrimSpace(p); p != "" {
			out = append(out, p)
		}
	}
	return out
}

func (s Spec) Validate() map[string]string {
	e := map[string]string{}
	if !nameRE.MatchString(s.Name) {
		e["name"] = "Use 3 to 30 small letters, digits or hyphens, starting with a letter."
	}
	if s.Cloud != "aws" && s.Cloud != "gcp" {
		e["cloud"] = "Choose AWS or GCP."
	}
	whole := func(field string, v, lo, hi int) {
		if v < lo || v > hi {
			e[field] = fmt.Sprintf("Enter a whole number from %d to %d.", lo, hi)
		}
	}
	whole("replicas", s.Replicas, 1, 30)
	whole("zones", s.Zones, 1, 3)
	whole("peak", s.Peak, 1, 100000)
	whole("per_replica", s.PerPod, 1, 100000)
	if s.Database != "none" && s.Database != "single" && s.Database != "multi" {
		e["database"] = "Choose no database, one zone or two zones."
	}
	if s.Rollout != "all" && s.Rollout != "canary" {
		e["rollout"] = "Choose all at once or canary."
	}
	known := false
	for _, t := range targets {
		known = known || s.SLO == t
	}
	if !known {
		e["slo"] = "Choose one of the listed targets."
	}
	perms := s.permissions()
	if len(perms) > 8 {
		e["access"] = "List at most 8 permissions."
	}
	for _, p := range perms {
		if len(p) > 60 || !accessRE.MatchString(p) {
			e["access"] = "Write permissions such as s3:GetObject or storage.objects.get, separated by commas."
		}
	}
	return e
}

type Finding struct {
	Level string         `json:"level"`
	Title string         `json:"title"`
	Why   string         `json:"why"`
	Fix   string         `json:"fix"`
	Patch map[string]any `json:"patch"`
}

type Zone struct {
	Zone     string  `json:"zone"`
	Pods     int     `json:"pods"`
	Left     int     `json:"left"`
	Need     int     `json:"need"`
	State    string  `json:"state"` // up, degraded, down
	Database string  `json:"database"`
	Minutes  float64 `json:"minutes"`
}

type Cause struct {
	Cause    string  `json:"cause"`
	PerMonth float64 `json:"per_month"`
	Minutes  float64 `json:"minutes"`
	Expected float64 `json:"expected"`
}

type File struct {
	Path string `json:"path"`
	Body string `json:"body"`
}

type Result struct {
	Ready    bool      `json:"ready"`
	Need     int       `json:"need"`
	Budget   float64   `json:"budget"`
	Expected float64   `json:"expected"`
	Findings []Finding `json:"findings"`
	Zones    []Zone    `json:"zones"`
	Causes   []Cause   `json:"causes"`
	Files    []File    `json:"files"`
	Note     string    `json:"note"`
}

func round(v float64) float64 { return math.Round(v*100) / 100 }

func spread(replicas, zones int) []int {
	out := make([]int, zones)
	for i := 0; i < replicas; i++ {
		out[i%zones]++
	}
	return out
}

// shortfall is the share of peak traffic that cannot be served with left replicas.
func shortfall(left, need int) float64 {
	if left >= need {
		return 0
	}
	return float64(need-left) / float64(need)
}

func drill(s Spec, need int) []Zone {
	var out []Zone
	for i, pods := range spread(s.Replicas, s.Zones) {
		z := Zone{Zone: string(rune('a' + i)), Pods: pods, Left: s.Replicas - pods, Need: need, State: "up", Database: "not affected"}
		app := zoneMin * shortfall(z.Left, need)
		db := 0.0
		switch {
		case s.Database == "none":
			z.Database = "no database"
		case i == 0 && s.Database == "single":
			db, z.Database = zoneMin, "lost until the zone returns"
		case i == 0:
			db, z.Database = dbFailover, "standby takes over in about 2 minutes"
		}
		z.Minutes = round(math.Max(app, db))
		if z.Left == 0 || db == zoneMin {
			z.State = "down"
		} else if z.Left < need {
			z.State = "degraded"
		}
		out = append(out, z)
	}
	return out
}

func causes(s Spec, need int, zones []Zone) ([]Cause, float64) {
	var out []Cause
	total := 0.0
	add := func(name string, rate, minutes float64) {
		out = append(out, Cause{name, round(rate), round(minutes), round(rate * minutes)})
		total += rate * minutes
	}
	zoneTotal := 0.0
	for _, z := range zones {
		zoneTotal += z.Minutes
	}
	rate := zoneRate * float64(len(zones))
	add("A zone goes out", rate, zoneTotal/float64(len(zones)))
	if s.Rollout == "all" {
		add("A bad release", releaseRate, releaseAll)
	} else {
		add("A bad release", releaseRate, releaseTried)
	}
	switch s.Database {
	case "single":
		add("The database server fails", dbRate, dbSingle)
	case "multi":
		add("The database server fails", dbRate, dbFailover)
	}
	crash := podMin * shortfall(s.Replicas-1, need)
	add("One replica crashes", podRate, crash)
	return out, round(total)
}

// survivors returns the fewest replicas that still carry peak load after the fullest zone is lost.
func survivors(need, zones int) int {
	for r := need; ; r++ {
		if r-spread(r, zones)[0] >= need {
			return r
		}
	}
}

func Review(s Spec) Result {
	need := (s.Peak + s.PerPod - 1) / s.PerPod
	r := Result{Need: need, Budget: round((100 - s.SLO) / 100 * monthMin), Findings: []Finding{}}
	r.Zones = drill(s, need)
	r.Causes, r.Expected = causes(s, need, r.Zones)
	add := func(level, title, why, fix string, patch map[string]any) {
		r.Findings = append(r.Findings, Finding{level, title, why, fix, patch})
	}
	zones := s.Zones
	if zones < 2 {
		zones = 3
		add("block", "Every replica is in one zone", "If that zone goes out, the whole service goes with it.",
			"Spread across 3 zones", map[string]any{"zones": 3})
	}
	if want := survivors(need, zones); want > 30 {
		add("block", "Peak load needs more replicas than this form allows",
			fmt.Sprintf("Peak needs %d replicas, and more to survive a lost zone. Raise what one replica can serve or split the service.", need), "", nil)
	} else if s.Replicas < want {
		add("block", "Too few replicas to lose a zone",
			fmt.Sprintf("Peak needs %d. With %d replicas, losing the fullest of %d zones leaves %d.", need, s.Replicas, zones, s.Replicas-spread(s.Replicas, zones)[0]),
			fmt.Sprintf("Run %d replicas", want), map[string]any{"replicas": want})
	}
	if s.Database == "single" {
		level := "caution"
		if s.SLO >= 99.9 {
			level = "block"
		}
		add(level, "The database has one copy", "A failed server or zone stops every request until it is restored.",
			"Add a standby in a second zone", map[string]any{"database": "multi"})
	}
	for _, p := range s.permissions() {
		if strings.Contains(p, "*") {
			narrow := "s3:GetObject, s3:PutObject"
			if s.Cloud == "gcp" {
				narrow = "storage.objects.get, storage.objects.create"
			}
			add("block", "Access is wider than the service needs", "A wildcard permission lets a fault or a stolen token reach far past this service.",
				"List the two actions it uses", map[string]any{"access": narrow})
			break
		}
	}
	if s.Rollout == "all" {
		add("caution", "A release reaches everyone at once", "A bad build is on all traffic until somebody notices and rolls it back.",
			"Release as a canary", map[string]any{"rollout": "canary"})
	}
	if r.Expected > r.Budget {
		fix, patch := "", map[string]any(nil)
		if len(r.Findings) == 0 {
			for i := len(targets) - 1; i >= 0; i-- {
				if b := (100 - targets[i]) / 100 * monthMin; r.Expected <= b {
					fix, patch = fmt.Sprintf("Set the target to %g%%", targets[i]), map[string]any{"slo": targets[i]}
					break
				}
			}
		}
		add("block", "The design does not fit its target",
			fmt.Sprintf("About %g minutes of downtime expected in 30 days against %g allowed.", r.Expected, r.Budget), fix, patch)
	}
	blocks := 0
	for _, f := range r.Findings {
		if f.Level == "block" {
			blocks++
		}
	}
	r.Ready = blocks == 0
	r.Files = Files(s, need)
	r.Note = note(s, r)
	return r
}

func note(s Spec, r Result) string {
	b := &strings.Builder{}
	state := "HELD"
	if r.Ready {
		state = "READY TO MERGE"
	}
	fmt.Fprintf(b, "%s: %s\nTarget %g%%: %g minutes allowed in 30 days, about %g expected.\n", s.Name, state, s.SLO, r.Budget, r.Expected)
	fmt.Fprintf(b, "%d replicas over %d zone(s), %d needed at peak.\n", s.Replicas, s.Zones, r.Need)
	for _, f := range r.Findings {
		fmt.Fprintf(b, "- %s: %s. %s\n", f.Level, f.Title, f.Why)
	}
	return b.String()
}
