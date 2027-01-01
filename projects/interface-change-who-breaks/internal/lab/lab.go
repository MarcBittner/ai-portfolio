// Package lab tries a change to a service's interface file on the programs that already call it.
package lab

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"sort"
	"strings"
	"sync"

	"google.golang.org/protobuf/reflect/protoreflect"

	"interfacechange/internal/team"
)

const (
	current = "current"
	// Safe, Wrong and Stops are what can happen to a team.
	Safe  = "safe"
	Wrong = "wrong"
	Stops = "stops"
)

// ErrNoSuch is returned for a change the page does not offer.
var ErrNoSuch = errors.New("there is no such change")

// Change is one of the five changes a visitor can pick.
type Change struct {
	ID     string `json:"id"`
	Title  string `json:"title"`
	Detail string `json:"detail"`
	Why    string `json:"why"`
	Fix    string `json:"fix"`

	moved  string
	stages []stage
}

type stage struct {
	title, variant string
	moved          bool
}

// Changes is the whole menu, in the order the page shows it.
var Changes = []Change{
	{ID: "new_field", Title: "Add a field", Detail: "A field is one named value. The service now also sends a region.",
		Why: "An old program skips a field it does not know. The JSON reader never asks for the new key."},
	{ID: "rename", Title: "Rename a field", Detail: "speed_mbps becomes bandwidth_mbps.", moved: "renamed",
		Why: "gRPC sends a field's number, not its name, so programs on gRPC still read it. JSON sends names, so the team reading speedMbps finds nothing and shows 0.",
		Fix: "Add the new name beside the old one, move the teams, then remove the old one.",
		stages: []stage{
			{"Add the new name beside the old one", "rename_beside", false},
			{"The teams move to the new name", "rename_beside", true},
			{"Remove the old field and reserve its number", "rename_removed", true},
		}},
	{ID: "reuse_number", Title: "Use a field number again", Detail: "speed_mbps is dropped and its number, 3, goes to a price.",
		Why: "The number is all a gRPC program sees. An old program reads the price as the speed, and nothing complains.",
		Fix: "Keep number 3 for the speed and give the price a new number.",
		stages: []stage{
			{"Give the price a new number", "reuse_new_number", false},
		}},
	{ID: "change_type", Title: "Change a field's type", Detail: "speed_mbps becomes text instead of a number.", moved: "retyped",
		Why: "A gRPC program that expects a number sets the text aside and reads 0. The JSON reader fails on the text. The create call sends a number the service no longer reads, so it is refused.",
		Fix: "Add a text field beside the number, move the teams, then remove the number.",
		stages: []stage{
			{"Add a text field beside the number", "type_beside", false},
			{"The teams move to the text field", "type_beside", true},
			{"Remove the number field and reserve its number", "type_removed", true},
		}},
	{ID: "remove_method", Title: "Remove a method", Detail: "A method is one thing a program can ask for. CloseConnection is taken out.", moved: "no-close",
		Why: "Only a team that calls the method notices, and it notices loudly.",
		Fix: "Keep the method and mark it deprecated, move the caller, then remove it.",
		stages: []stage{
			{"Keep the method and mark it deprecated", "method_kept", false},
			{"Support stops calling it", "method_kept", true},
			{"Remove the method", "remove_method", true},
		}},
}

// Team is what one team's program read before and after.
type Team struct {
	Name    string `json:"name"`
	Built   string `json:"built"`
	Now     string `json:"now"`
	After   string `json:"after"`
	Verdict string `json:"verdict"`
	Saw     string `json:"saw,omitempty"`
}

// Rule is the outcome of one `buf breaking` rule set.
type Rule struct {
	Set      string    `json:"set"`
	Label    string    `json:"label"`
	Findings []Finding `json:"findings"`
}

// Result is one trial: the changed lines, the four teams and the rule check.
type Result struct {
	Diff  []Line   `json:"diff"`
	Teams []Team   `json:"teams"`
	Rules []Rule   `json:"rules"`
	Notes []string `json:"notes"`
	Calls int      `json:"calls"`
}

// Stage is one step of the safe way, tried like any other change.
type Stage struct {
	Title  string `json:"title"`
	Result Result `json:"result"`
}

// Twice is the outcome of sending one create request two times at once.
type Twice struct {
	First      string `json:"first"`
	Second     string `json:"second"`
	Other      string `json:"other"`
	Made       int    `json:"made"`
	Overlapped bool   `json:"overlapped"`
}

// Lab holds the interface files and the built team programs.
type Lab struct {
	protos, clients, cache string

	mu        sync.Mutex
	described map[string]protoreflect.ServiceDescriptor
}

// New points a lab at the interface files and the team programs.
func New(protos, clients string) (*Lab, error) {
	protos, err := filepath.Abs(protos)
	if err != nil {
		return nil, err
	}
	cache, err := os.MkdirTemp("", "buf")
	if err != nil {
		return nil, err
	}
	return &Lab{protos: protos, clients: clients, cache: cache, described: map[string]protoreflect.ServiceDescriptor{}}, nil
}

func find(id string) (Change, error) {
	for _, c := range Changes {
		if c.ID == id {
			return c, nil
		}
	}
	return Change{}, ErrNoSuch
}

// Try calls the changed service with the programs the teams run today.
func (l *Lab) Try(ctx context.Context, id string) (Result, error) {
	if _, err := find(id); err != nil {
		return Result{}, err
	}
	return l.try(ctx, id, false)
}

// Safe tries every step of the safe way for a change.
func (l *Lab) Safe(ctx context.Context, id string) ([]Stage, error) {
	c, err := find(id)
	if err != nil {
		return nil, err
	}
	if len(c.stages) == 0 {
		return nil, ErrNoSuch
	}
	var out []Stage
	base := current
	for _, s := range c.stages {
		moved := ""
		if s.moved {
			moved = c.moved
		}
		r, err := l.run(ctx, s.variant, base, moved)
		if err != nil {
			return nil, err
		}
		out = append(out, Stage{s.title, r})
		base = s.variant
	}
	return out, nil
}

// try runs one version of the file against the teams, moved or not.
func (l *Lab) try(ctx context.Context, variant string, moved bool) (Result, error) {
	m := ""
	if moved {
		m = map[string]string{"rename_removed": "renamed", "type_removed": "retyped", "remove_method": "no-close"}[variant]
	}
	return l.run(ctx, variant, current, m)
}

type program struct {
	name, built, binary string
	args                []string
	json                bool
}

// programs lists the four teams as they are built now, or after they have moved.
func programs(moved string) []program {
	p := []program{
		{name: "Billing", built: "built from version 1 of the file, calls over gRPC", binary: "client-v1", args: []string{"-team=billing"}},
		{name: "Reports", built: "reads JSON by key name, no generated code", binary: "client-json", args: []string{"-key=speedMbps"}, json: true},
		{name: "Support", built: "built from version 2 of the file, calls over gRPC", binary: "client-v2", args: []string{"-team=support"}},
		{name: "Orders", built: "built from version 3 of the file, calls over gRPC", binary: "client-v3", args: []string{"-team=orders"}},
	}
	switch moved {
	case "renamed", "retyped":
		key := map[string]string{"renamed": "bandwidthMbps", "retyped": "speedText"}[moved]
		for _, i := range []int{0, 3} {
			p[i].binary = "client-" + moved
			p[i].built = "rebuilt from the new file, calls over gRPC"
		}
		p[1].args, p[1].built = []string{"-key=" + key}, "now reads the "+key+" key from JSON"
	case "no-close":
		p[2].args = append(p[2].args, "-close=false")
		p[2].built = "new release that no longer closes connections here"
	}
	return p
}

func (l *Lab) call(ctx context.Context, p program, s *service) (team.Report, error) {
	args := append([]string{}, p.args...)
	if p.json {
		args = append(args, "-url="+s.jsonURL)
	} else {
		args = append(args, "-addr="+s.grpcAddr)
	}
	var r team.Report
	out, err := exec.CommandContext(ctx, filepath.Join(l.clients, p.binary), args...).Output()
	if err != nil {
		return r, fmt.Errorf("%s: %w", p.binary, err)
	}
	return r, json.Unmarshal(out, &r)
}

// teamsAgainst starts one version of the service and lets each program call it.
func (l *Lab) teamsAgainst(ctx context.Context, variant string, progs []program) ([]team.Report, error) {
	desc, err := l.describe(ctx, variant)
	if err != nil {
		return nil, err
	}
	s, err := start(desc)
	if err != nil {
		return nil, err
	}
	defer s.stop()
	var out []team.Report
	for _, p := range progs {
		r, err := l.call(ctx, p, s)
		if err != nil {
			return nil, err
		}
		out = append(out, r)
	}
	return out, nil
}

func say(r team.Report) string {
	var parts []string
	for _, k := range []string{"created", "speed", "status", "close"} {
		if v, ok := r.Reads[k]; ok {
			parts = append(parts, v)
		}
	}
	if r.Error != "" {
		parts = append(parts, "error "+r.Error)
	}
	return strings.Join(parts, ", ")
}

// saw is what arrived at a program: the JSON body, or the fields it newly could not place.
func saw(now, after team.Report) string {
	var fresh []string
	for _, f := range after.Aside {
		if !slices.Contains(now.Aside, f) {
			fresh = append(fresh, f)
		}
	}
	if len(fresh) > 0 {
		return "set aside without an error: " + strings.Join(fresh, ", ")
	}
	return after.Saw
}

// judge compares what a program read with what it reads today: only the answers decide.
func judge(now, after team.Report) string {
	if after.Error != "" {
		return Stops
	}
	keys := make([]string, 0, len(after.Reads))
	for k := range after.Reads {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	for _, k := range keys {
		if after.Reads[k] != now.Reads[k] {
			return Wrong
		}
	}
	return Safe
}

func (l *Lab) file(variant string) (string, error) {
	b, err := os.ReadFile(filepath.Join(l.protos, variant, "connection", "v1", "connection.proto"))
	return string(b), err
}

func (l *Lab) run(ctx context.Context, variant, base, moved string) (Result, error) {
	var res Result
	now, err := l.teamsAgainst(ctx, current, programs(""))
	if err != nil {
		return res, err
	}
	progs := programs(moved)
	after, err := l.teamsAgainst(ctx, variant, progs)
	if err != nil {
		return res, err
	}
	for i, p := range progs {
		res.Calls += now[i].Calls + after[i].Calls
		res.Teams = append(res.Teams, Team{Name: p.name, Built: p.built, Now: say(now[i]), After: say(after[i]),
			Verdict: judge(now[i], after[i]), Saw: saw(now[i], after[i])})
	}
	before, err := l.file(base)
	if err != nil {
		return res, err
	}
	changed, err := l.file(variant)
	if err != nil {
		return res, err
	}
	res.Diff = diff(before, changed)
	res.Rules, res.Notes = []Rule{}, []string{}
	if len(res.Diff) == 0 {
		return res, nil
	}
	for _, set := range [][2]string{{"FILE", "Default rules (FILE)"}, {"WIRE_JSON", "Rules for JSON too (WIRE_JSON)"}, {"WIRE", "Wire-only rules (WIRE)"}} {
		found, err := l.breaking(ctx, variant, base, set[0])
		if err != nil {
			return res, err
		}
		res.Rules = append(res.Rules, Rule{set[0], set[1], found})
	}
	res.Notes = disagreements(res)
	return res, nil
}

// disagreements says where the rule check and the real calls do not tell the same story.
func disagreements(r Result) []string {
	safe := 0
	for _, t := range r.Teams {
		if t.Verdict == Safe {
			safe++
		}
	}
	file, json, wire, broken := len(r.Rules[0].Findings), len(r.Rules[1].Findings), len(r.Rules[2].Findings), len(r.Teams)-safe
	out := []string{}
	switch {
	case file > 0 && broken == 0:
		out = append(out, "The default rules flag this, yet all 4 teams work, because they moved first. The check fails until someone accepts the change.")
	case file > 0 && safe > broken:
		out = append(out, fmt.Sprintf("The default rules flag this, yet %d of 4 teams work. Those rules also guard the source code generated from the file, not only what gRPC sends.", safe))
	}
	switch {
	case wire == 0 && broken == 1:
		out = append(out, "The wire-only rules pass this, yet 1 of 4 teams stops or reads wrong.")
	case wire == 0 && broken > 1:
		out = append(out, fmt.Sprintf("The wire-only rules pass this, yet %d of 4 teams stop or read wrong.", broken))
	}
	if wire == 0 && broken > 0 {
		if json > 0 {
			out = append(out, "The rules for JSON too (WIRE_JSON) catch it, because they also compare the names that JSON sends.")
		} else {
			out = append(out, "The rules for JSON too (WIRE_JSON) pass it as well: they do not look for a removed method.")
		}
	}
	return out
}

// Twice sends one create request two times at once with the same key, then the key with other content.
func (l *Lab) Twice(ctx context.Context) (Twice, error) {
	var out Twice
	desc, err := l.describe(ctx, current)
	if err != nil {
		return out, err
	}
	s, err := start(desc)
	if err != nil {
		return out, err
	}
	defer s.stop()
	r, err := l.call(ctx, program{binary: "client-v3", args: []string{"-twice"}}, s)
	if err != nil {
		return out, err
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	return Twice{First: r.First, Second: r.Second, Other: r.Other, Made: s.made, Overlapped: s.overlapped}, nil
}
