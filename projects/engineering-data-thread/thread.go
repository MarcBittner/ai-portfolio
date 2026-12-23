package main

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"regexp"
	"slices"
	"strconv"
	"strings"
)

const (
	Public = iota
	Controlled
	Restricted
)

type Version struct {
	ID     int      `json:"-"`
	Key    string   `json:"key"`
	N      int      `json:"n"`
	Value  float64  `json:"value"`
	Note   string   `json:"note"`
	URI    string   `json:"uri"`
	Hash   string   `json:"hash"`
	Inputs []string `json:"inputs"`
}

type Artifact struct {
	Key    string     `json:"key"`
	Kind   string     `json:"kind"`
	Title  string     `json:"title"`
	Owner  string     `json:"owner"`
	Level  int        `json:"level"`
	Unit   string     `json:"unit"`
	Op     string     `json:"op"`
	Proves string     `json:"proves"`
	Latest *Version   `json:"-"`
	All    []*Version `json:"-"`
}

type Graph struct {
	Items map[string]*Artifact
	Order []string
	ByRef map[string]*Version
}

func ref(key string, n int) string { return key + " v" + strconv.Itoa(n) }

// versionHash covers the input hashes, so a change anywhere upstream changes every hash built on it.
func versionHash(v *Version, inputHashes []string) string {
	in := slices.Clone(inputHashes)
	slices.Sort(in)
	s := fmt.Sprintf("%q %d %s %q %q %s", v.Key, v.N, strconv.FormatFloat(v.Value, 'g', -1, 64), v.Note, v.URI, strings.Join(in, ","))
	sum := sha256.Sum256([]byte(s))
	return hex.EncodeToString(sum[:])
}

func (g *Graph) Verify() []string {
	bad := []string{}
	for _, key := range g.Order {
		for _, v := range g.Items[key].All {
			in := []string{}
			for _, r := range v.Inputs {
				if u := g.ByRef[r]; u != nil {
					in = append(in, u.Hash)
				}
			}
			if versionHash(v, in) != v.Hash {
				bad = append(bad, ref(v.Key, v.N))
			}
		}
	}
	return bad
}

// outdated lists every upstream version of v that has since been replaced.
func (g *Graph) outdated(v *Version) []string {
	out, seen := []string{}, map[string]bool{}
	var walk func(*Version)
	walk = func(x *Version) {
		for _, r := range x.Inputs {
			u := g.ByRef[r]
			if u == nil || seen[r] {
				continue
			}
			seen[r] = true
			if latest := g.Items[u.Key].Latest; latest.N != u.N {
				out = append(out, fmt.Sprintf("%s (now v%d)", r, latest.N))
			}
			walk(u)
		}
	}
	walk(v)
	slices.Sort(out)
	return out
}

func meets(value float64, op string, limit float64) bool {
	if op == ">=" {
		return value >= limit
	}
	return value <= limit
}

type Status struct {
	State    string   `json:"state"`
	Why      string   `json:"why"`
	Evidence string   `json:"evidence"`
	Outdated []string `json:"-"`
}

func (g *Graph) evidenceFor(req string) *Artifact {
	for _, k := range g.Order {
		if a := g.Items[k]; a.Proves == req {
			return a
		}
	}
	return nil
}

func (g *Graph) Status(req string) Status {
	r := g.Items[req]
	e := g.evidenceFor(req)
	if e == nil {
		return Status{State: "no-evidence", Why: "Nothing in the thread verifies this requirement."}
	}
	v := e.Latest
	s := Status{Evidence: ref(e.Key, v.N), Outdated: g.outdated(v)}
	switch {
	case len(s.Outdated) > 0:
		s.State, s.Why = "stale", "Built on "+strings.Join(s.Outdated, ", ")+"."
	case !meets(v.Value, r.Op, r.Latest.Value):
		s.State, s.Why = "failed", fmt.Sprintf("Result %g %s does not meet %s %g %s.", v.Value, r.Unit, r.Op, r.Latest.Value, r.Unit)
	default:
		s.State, s.Why = "verified", fmt.Sprintf("Result %g %s meets %s %g %s on current inputs.", v.Value, r.Unit, r.Op, r.Latest.Value, r.Unit)
	}
	return s
}

// statusFor is Status without the names or figures of anything above the caller's level.
func (g *Graph) statusFor(req string, clearance int) Status {
	if e := g.evidenceFor(req); e != nil && e.Level > clearance {
		return Status{State: "withheld", Why: "The evidence is above your level."}
	}
	st := g.Status(req)
	for _, r := range st.Outdated {
		key, _, _ := strings.Cut(r, " ")
		if g.Items[key].Level > clearance {
			st.Why = "Built on inputs that have since changed."
		}
	}
	return st
}

type Verdict struct {
	Verdict string   `json:"verdict"`
	Reason  string   `json:"reason"`
	Cites   []string `json:"cites"`
}

var (
	itemRe   = regexp.MustCompile(`(?i)\b(REQ|MOD|SIM|TEST)-(\d+)\b(?:\s+v(\d+))?`)
	figureRe = regexp.MustCompile(`(?i)(\d+(?:\.\d+)?)\s*(mm|kg|hz|cycles)\b`)
)

// CheckClaim judges an agent's sentence against the thread, using only what the caller may see.
func (g *Graph) CheckClaim(claim string, clearance int) Verdict {
	v := Verdict{Cites: []string{}}
	say := func(verdict, format string, args ...any) Verdict {
		v.Verdict, v.Reason = verdict, fmt.Sprintf(format, args...)
		return v
	}
	var req, ev *Artifact
	cited := map[string]int{}
	for _, m := range itemRe.FindAllStringSubmatch(claim, -1) {
		key := strings.ToUpper(m[1]) + "-" + m[2]
		a := g.Items[key]
		// A hidden item and a missing item get the same answer, so the check cannot be used to probe.
		if a == nil || a.Level > clearance {
			return say("unknown", "%s is not an item you can see.", key)
		}
		if m[3] != "" {
			n, _ := strconv.Atoi(m[3])
			if g.ByRef[ref(key, n)] == nil {
				return say("unsupported", "%s has no version %s.", key, m[3])
			}
			cited[key] = n
		}
		switch {
		case a.Kind == "requirement":
			req = a
		case a.Proves != "":
			ev = a
		}
	}
	if req == nil && ev != nil {
		req = g.Items[ev.Proves]
		if req.Level > clearance {
			return say("unknown", "The requirement behind %s is not visible to you.", ev.Key)
		}
	}
	if req == nil {
		return say("unsupported", "Name a requirement or a piece of evidence, for example REQ-1.")
	}
	real := g.evidenceFor(req.Key)
	if real == nil {
		return say("unsupported", "Nothing in the thread verifies %s.", req.Key)
	}
	if ev != nil && ev != real {
		return say("unsupported", "%s does not verify %s.", ev.Key, req.Key)
	}
	if real.Level > clearance {
		return say("unknown", "The evidence for %s is above your level.", req.Key)
	}
	st := g.statusFor(req.Key, clearance)
	v.Cites = []string{ref(req.Key, req.Latest.N) + " " + req.Latest.Hash[:12], st.Evidence + " " + real.Latest.Hash[:12]}
	if n, ok := cited[real.Key]; ok && n != real.Latest.N {
		return say("stale", "The claim cites %s; the current version is v%d.", ref(real.Key, n), real.Latest.N)
	}
	if n, ok := cited[req.Key]; ok && n != req.Latest.N {
		return say("stale", "The claim cites %s; the current version is v%d.", ref(req.Key, n), req.Latest.N)
	}
	for _, m := range figureRe.FindAllStringSubmatch(claim, -1) {
		f, _ := strconv.ParseFloat(m[1], 64)
		if strings.EqualFold(m[2], req.Unit) && f != real.Latest.Value && f != req.Latest.Value {
			return say("unsupported", "%g %s is not in the record. The result is %g %s and the limit is %g %s.", f, req.Unit, real.Latest.Value, req.Unit, req.Latest.Value, req.Unit)
		}
	}
	switch st.State {
	case "verified":
		return say("supported", "%s", st.Why)
	case "stale":
		return say("stale", "%s", st.Why)
	}
	return say("unsupported", "%s", st.Why)
}
