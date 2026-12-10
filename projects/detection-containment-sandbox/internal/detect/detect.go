// Package detect holds the detections. Each rule is one Go file; its tests sit in rules_test.go.
package detect

import (
	"embed"
	"slices"
	"sort"
)

// Event is one normalised record from any of the four feeds.
type Event struct {
	ID     string            `json:"id"`
	At     int               `json:"at"` // seconds since 02:00 UTC on the replayed night
	Source string            `json:"source"`
	Asset  string            `json:"asset"`
	Action string            `json:"action"`
	Fields map[string]string `json:"fields"`
}

type Alert struct {
	Rule      string   `json:"rule"`
	Technique string   `json:"technique"`
	Severity  string   `json:"severity"`
	Asset     string   `json:"asset"`
	Summary   string   `json:"summary"`
	Evidence  []string `json:"evidence"`
}

// Rule is a detection as code. Run sees the whole window, so it can describe behaviour across events.
type Rule struct {
	ID        string                        `json:"id"`
	Name      string                        `json:"name"`
	Technique string                        `json:"technique"`
	Severity  string                        `json:"severity"`
	Source    string                        `json:"source"`
	File      string                        `json:"file"`
	Run       func([]Event, Tuning) []Match `json:"-"`
}

type Match struct {
	Asset    string
	Summary  string
	Evidence []string
}

// Tuning is every way a rule may be narrowed. A change to it goes through the same gate as a rule change.
type Tuning struct {
	TrustedReaders []string `json:"trustedReaders,omitempty"`
	TrustedBeacons []string `json:"trustedBeacons,omitempty"`
	ServersOnly    bool     `json:"serversOnly,omitempty"`
	MinBeacons     int      `json:"minBeacons,omitempty"`
}

func Rules() []Rule {
	return []Rule{shellThenMetadata, roleCredentialOffsite, credentialDump, regularBeacon}
}

//go:embed *.go
var sources embed.FS

// Source returns the Go file that is actually compiled into this binary.
func Source(file string) (string, bool) {
	ok := file == "rules_test.go" || slices.ContainsFunc(Rules(), func(r Rule) bool { return r.File == file })
	if !ok {
		return "", false
	}
	b, err := sources.ReadFile(file)
	return string(b), err == nil
}

func Run(events []Event, t Tuning) []Alert {
	sorted := slices.Clone(events)
	sort.SliceStable(sorted, func(i, j int) bool { return sorted[i].At < sorted[j].At })
	alerts := []Alert{}
	for _, r := range Rules() {
		for _, m := range r.Run(sorted, t) {
			alerts = append(alerts, Alert{r.ID, r.Technique, r.Severity, m.Asset, m.Summary, m.Evidence})
		}
	}
	return alerts
}
