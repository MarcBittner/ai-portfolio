// Package authz signs identity-provider tokens and decides what a person may do.
package authz

import (
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/json"
	"errors"
	"strings"
)

type Person struct {
	ID     string   `json:"id"`
	Name   string   `json:"name"`
	Org    string   `json:"org"`
	Groups []string `json:"groups"`
}

type Action string

const (
	ViewFleet Action = "view fleet"
	ViewSpend Action = "view spend"
	RunJobs   Action = "run jobs"
	FixNodes  Action = "cordon nodes"
	SellIdle  Action = "offer or recall capacity"
	ReadAudit Action = "read audit log"
)

var roleGrants = map[string][]Action{
	"admin":      {ViewFleet, ViewSpend, RunJobs, FixNodes, SellIdle, ReadAudit},
	"operator":   {ViewFleet, RunJobs, FixNodes},
	"researcher": {ViewFleet, RunJobs},
	"finance":    {ViewFleet, ViewSpend, ReadAudit},
}

// GroupRoles is each organization's mapping from identity-provider groups to roles.
var GroupRoles = map[string]map[string]string{
	"helix":  {"gpu-admins": "admin", "sre-oncall": "operator", "research": "researcher", "finance": "finance"},
	"quartz": {"platform-owners": "admin", "ml-eng": "researcher"},
}

var OrgNames = map[string]string{"helix": "Helix Research Lab", "quartz": "Quartz Inference"}

var People = []Person{
	{ID: "priya", Name: "Priya (platform lead)", Org: "helix", Groups: []string{"gpu-admins"}},
	{ID: "sam", Name: "Sam (on-call engineer)", Org: "helix", Groups: []string{"sre-oncall"}},
	{ID: "lin", Name: "Lin (researcher)", Org: "helix", Groups: []string{"research"}},
	{ID: "dana", Name: "Dana (finance)", Org: "helix", Groups: []string{"finance"}},
	{ID: "omar", Name: "Omar (admin at another company)", Org: "quartz", Groups: []string{"platform-owners"}},
}

func Find(id string) (Person, bool) {
	for _, p := range People {
		if p.ID == id {
			return p, true
		}
	}
	return Person{}, false
}

func Roles(p Person) []string {
	var out []string
	for _, g := range p.Groups {
		if r, ok := GroupRoles[p.Org][g]; ok {
			out = append(out, r)
		}
	}
	return out
}

func Allowed(p Person, a Action) bool {
	for _, r := range Roles(p) {
		for _, g := range roleGrants[r] {
			if g == a {
				return true
			}
		}
	}
	return false
}

// Signer stands in for the identity provider: it issues HMAC-signed tokens.
type Signer struct{ key []byte }

func NewSigner() Signer {
	k := make([]byte, 32)
	if _, err := rand.Read(k); err != nil {
		panic(err)
	}
	return Signer{k}
}

func (s Signer) mac(b string) string {
	h := hmac.New(sha256.New, s.key)
	h.Write([]byte(b))
	return base64.RawURLEncoding.EncodeToString(h.Sum(nil))
}

func (s Signer) Issue(p Person) string {
	j, _ := json.Marshal(p)
	b := base64.RawURLEncoding.EncodeToString(j)
	return b + "." + s.mac(b)
}

func (s Signer) Verify(token string) (Person, error) {
	var p Person
	b, sig, ok := strings.Cut(token, ".")
	if !ok || !hmac.Equal([]byte(sig), []byte(s.mac(b))) {
		return p, errors.New("bad signature")
	}
	j, err := base64.RawURLEncoding.DecodeString(b)
	if err != nil {
		return p, err
	}
	return p, json.Unmarshal(j, &p)
}
