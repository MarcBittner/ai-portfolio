package web

import (
	"fmt"
	"regexp"
	"strings"

	"cutoffcheck/internal/code"
	"cutoffcheck/internal/engine"
	"cutoffcheck/internal/netmodel"
	"cutoffcheck/internal/pipeline"
)

type Path struct {
	Title string       `json:"title"`
	Hops  []engine.Hop `json:"hops"`
}

type Connection struct {
	Text   string `json:"text"`
	Works  bool   `json:"works"`
	Worked bool   `json:"worked"`
}

type Result struct {
	// Kind is "check" for a proposed change and "hand" for a change made on a device.
	Kind        string             `json:"kind"`
	Verdict     string             `json:"verdict"` // stopped, applied, nochange, restored
	Headline    string             `json:"headline"`
	Summary     string             `json:"summary"`
	Change      string             `json:"change"`
	Lines       []code.Line        `json:"lines"`
	Path        *Path              `json:"path,omitempty"`
	Connections []Connection       `json:"connections"`
	Lost        []engine.Flow      `json:"lost"`
	Opened      []engine.Flow      `json:"opened"`
	Broken      []engine.Violation `json:"broken"`
	Pieces      int                `json:"pieces"`
	LostPieces  int                `json:"lost_pieces"`
	OpenPieces  int                `json:"open_pieces"`
	Found       []string           `json:"found"`
	Plan        string             `json:"plan"`
	Seconds     Seconds            `json:"seconds"`
}

type Seconds struct {
	Plan  float64 `json:"plan"`
	Check float64 `json:"check"`
	Apply float64 `json:"apply"`
}

var idLine = regexp.MustCompile(`^\s*[-+~]?\s*id\s+=`)

// planText keeps what a reader of terraform plan looks at.
func planText(raw string) string {
	var keep []string
	on := false
	for _, line := range strings.Split(raw, "\n") {
		if strings.HasPrefix(line, "Terraform used the selected") || strings.HasPrefix(line, "Note: Objects have changed") ||
			strings.HasPrefix(line, "No changes.") || strings.HasPrefix(line, "Terraform will perform") {
			on = true
		}
		if strings.HasPrefix(line, "Saved the plan to") || strings.HasPrefix(line, "──") {
			on = false
		}
		// The id is the device and name over again, and "-> null" is how Terraform writes "gone".
		if on && !idLine.MatchString(line) {
			keep = append(keep, strings.ReplaceAll(line, " -> null", ""))
		}
	}
	return strings.TrimSpace(strings.Join(keep, "\n"))
}

func because(topo netmodel.Topology, t engine.Trace) string {
	f := t.Fail
	if f == nil {
		return ""
	}
	where := "the " + strings.ToLower(topo.Name(f.Device))
	why := map[string]string{
		"state":       "drops it, because it never saw the request",
		"loop":        "sends it round in a circle",
		"noroute":     "has no route onward",
		"discard":     "throws it away",
		"nomember":    "has no server in service for it",
		"private":     "would have to send it across the internet to a private address",
		"translation": "has no translation for it",
		"rule":        "drops it",
	}[f.Kind]
	if f.Kind == "rule" {
		if f.Rule == "" {
			why = "drops it: no firewall rule allows it"
		} else {
			why = "drops it under its firewall rule '" + f.Rule + "'"
		}
	}
	if f.Way == "answer" && f.Kind == "state" {
		return "The request arrives, but the answer takes another way back: " + where + " " + why + "."
	}
	if f.Way == "answer" {
		return "The request arrives, but the answer does not come back: " + where + " " + why + "."
	}
	return "The request never arrives: " + where + " " + why + "."
}

// several names a second lost connection of the same people, and counts the rest.
func several(first, second string, more int) string {
	for _, verb := range []string{" lose ", " loses "} {
		who, _, ok := strings.Cut(first, verb)
		if what, same := strings.CutPrefix(second, who+verb); ok && same && more == 1 {
			return first + " and " + what
		}
	}
	if more == 1 {
		return first + ", and 1 more connection"
	}
	return fmt.Sprintf("%s, and %d more connections", first, more)
}

func path(topo netmodel.Topology, p engine.Packet, t engine.Trace) *Path {
	to := p.Destination()
	return &Path{fmt.Sprintf("One packet: %s to %s, %s", p.Source(), to, engine.ServiceName(p.Proto, int(p.Port))), t.Hops}
}

// answer turns the comparison into what the page shows.
func answer(topo netmodel.Topology, after netmodel.Config, r pipeline.Result) (*Result, error) {
	rep := r.Report
	net, err := engine.Build(topo, after)
	if err != nil {
		return nil, err
	}
	out := &Result{Lost: rep.Lost, Opened: rep.Opened, Broken: rep.Broken, Pieces: rep.Pieces,
		LostPieces: rep.LostPieces, OpenPieces: rep.OpenPieces}
	var cut []engine.ConnResult
	for _, c := range rep.Connections {
		out.Connections = append(out.Connections, Connection{c.Sentence, c.After, c.Before})
		if c.Before && !c.After {
			cut = append(cut, c)
		}
	}
	switch {
	case len(cut) > 0:
		out.Headline = cut[0].Short
		if n := len(cut) - 1; n > 0 {
			out.Headline = several(cut[0].Short, cut[1].Short, n)
		}
		out.Summary = because(topo, cut[0].Trace)
		out.Path = path(topo, cut[0].Packet, cut[0].Trace)
	case len(rep.Broken) > 0:
		v := rep.Broken[0]
		out.Headline = "this change breaks a written standard"
		out.Summary = v.Standard + " Now it can: " + v.Example + "."
		out.Path = path(topo, v.Packet, net.Walk(v.Packet))
	case rep.NewlyOpen != nil:
		out.Path = path(topo, *rep.NewlyOpen, net.Walk(*rep.NewlyOpen))
	default:
		first := rep.Connections[0]
		out.Path = path(topo, first.Packet, first.Trace)
	}
	return out, nil
}
