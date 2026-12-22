package main

import "strings"

type Person struct {
	Name   string   `json:"name"`
	Groups []string `json:"groups"`
}

type Agent struct {
	ID     string   `json:"id"`
	Secret string   `json:"-"`
	Scopes []string `json:"scopes"`
}

type Rule struct {
	ID      string `json:"id"`
	Method  string `json:"method"`
	Prefix  string `json:"prefix"`
	Scope   string `json:"scope"`
	Group   string `json:"group,omitempty"`
	Purpose string `json:"purpose"`
}

var people = map[string]Person{
	"sam":  {"sam", []string{"support", "release-managers"}},
	"dana": {"dana", []string{"support"}},
}

var agents = map[string]Agent{
	"support-agent": {"support-agent", "demo-support-secret", []string{"tickets:read", "tickets:write", "deploy:write"}},
}

// HumanOnly scopes are issued only through token exchange on behalf of a signed-in person.
var humanOnly = map[string]bool{"deploy:write": true}

var rules = []Rule{
	{"R1", "GET", "/tickets", "tickets:read", "", "read support tickets"},
	{"R2", "POST", "/tickets", "tickets:write", "", "reply to a ticket"},
	{"R3", "POST", "/deploys", "deploy:write", "release-managers", "start a production deploy"},
}

type Decision struct {
	Allow  bool   `json:"allow"`
	Rule   string `json:"rule"`
	Reason string `json:"reason"`
}

// Decide is deny by default: a call needs a matching rule, its scope, and its group if it names one.
func Decide(c Claims, method, path string) Decision {
	for _, r := range rules {
		if r.Method != method || (path != r.Prefix && !strings.HasPrefix(path, r.Prefix+"/")) {
			continue
		}
		if !c.Has(r.Scope) {
			return Decision{false, r.ID, "token lacks scope " + r.Scope}
		}
		if r.Group != "" {
			p, ok := people[c.Sub]
			if !ok || !contains(p.Groups, r.Group) {
				return Decision{false, r.ID, "needs a person in group " + r.Group}
			}
		}
		return Decision{true, r.ID, "scope " + r.Scope + " allows " + r.Purpose}
	}
	return Decision{false, "default", "no rule allows " + method + " " + path}
}

func contains(l []string, s string) bool {
	for _, v := range l {
		if v == s {
			return true
		}
	}
	return false
}
