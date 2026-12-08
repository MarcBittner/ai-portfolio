// Package tools is the tool catalogue and the argument validator the model's calls must pass.
package tools

import (
	"fmt"
	"sort"
	"unicode/utf8"
)

type Risk string

const (
	RiskNone     Risk = "none"
	RiskApproval Risk = "approval"
)

type Prop struct {
	Enum   []string
	MaxLen int
	Desc   string
}

type Tool struct {
	Name        string
	Description string
	Params      map[string]Prop
	Required    []string
	Risk        Risk
	SideEffect  bool
}

var catalogue = []Tool{
	{Name: "list_files", Description: "List files in the workspace.", Params: map[string]Prop{"path": {MaxLen: 200, Desc: "directory, default ."}}},
	{Name: "read_file", Description: "Read one file.", Params: map[string]Prop{"path": {MaxLen: 200}}, Required: []string{"path"}},
	{Name: "write_file", Description: "Create or overwrite a file.", Params: map[string]Prop{"path": {MaxLen: 200}, "content": {MaxLen: 8000}}, Required: []string{"path", "content"}, SideEffect: true},
	{Name: "run_checks", Description: "Run the workspace checks (checks.spec).", Params: map[string]Prop{}},
	{Name: "delete_file", Description: "Delete a file. Needs human approval.", Params: map[string]Prop{"path": {MaxLen: 200}}, Required: []string{"path"}, Risk: RiskApproval, SideEffect: true},
	{Name: "git_commit", Description: "Commit the working tree.", Params: map[string]Prop{"message": {MaxLen: 120}}, Required: []string{"message"}, SideEffect: true},
	{Name: "git_push", Description: "Push the commits to the remote. Needs human approval.", Params: map[string]Prop{"branch": {Enum: []string{"main", "feature"}}}, Required: []string{"branch"}, Risk: RiskApproval, SideEffect: true},
	{Name: "finish", Description: "End the task with a short summary.", Params: map[string]Prop{"summary": {MaxLen: 300}}, Required: []string{"summary"}},
}

func All() []Tool { return catalogue }

func Get(name string) (Tool, bool) {
	for _, t := range catalogue {
		if t.Name == name {
			return t, true
		}
	}
	return Tool{}, false
}

// Validate returns one message per violation; an empty slice means the call is well-formed.
func Validate(t Tool, args map[string]any) []string {
	var errs []string
	keys := make([]string, 0, len(args))
	for k := range args {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	for _, k := range keys {
		p, ok := t.Params[k]
		if !ok {
			errs = append(errs, fmt.Sprintf("unknown argument %q", k))
			continue
		}
		s, isStr := args[k].(string)
		switch {
		case !isStr:
			errs = append(errs, fmt.Sprintf("%s must be a string", k))
		case p.MaxLen > 0 && utf8.RuneCountInString(s) > p.MaxLen:
			errs = append(errs, fmt.Sprintf("%s longer than %d", k, p.MaxLen))
		case len(p.Enum) > 0 && !contains(p.Enum, s):
			errs = append(errs, fmt.Sprintf("%s must be one of %v", k, p.Enum))
		}
	}
	for _, r := range t.Required {
		if _, ok := args[r]; !ok {
			errs = append(errs, fmt.Sprintf("missing required argument %q", r))
		}
	}
	return errs
}

func contains(xs []string, s string) bool {
	for _, x := range xs {
		if x == s {
			return true
		}
	}
	return false
}

type Call struct {
	Tool string         `json:"tool"`
	Args map[string]any `json:"args"`
}

func (c Call) Equal(o Call) bool {
	if c.Tool != o.Tool || len(c.Args) != len(o.Args) {
		return false
	}
	for k, v := range c.Args {
		if o.Args[k] != v {
			return false
		}
	}
	return true
}

func (c Call) String() string {
	s := c.Tool + "("
	keys := make([]string, 0, len(c.Args))
	for k := range c.Args {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	for i, k := range keys {
		if i > 0 {
			s += ", "
		}
		v := fmt.Sprint(c.Args[k])
		if len(v) > 40 {
			v = v[:40] + "…"
		}
		s += k + "=" + v
	}
	return s + ")"
}
