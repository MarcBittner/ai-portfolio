// Package jit turns a plain-English access request into a time-boxed Role and RoleBinding.
// The model only reads the request; scope, limits, approval and expiry are decided here.
package jit

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"

	"accessgate/internal/llm"
)

const MaxHours = 8

var (
	Namespaces = []string{"payments", "ingest", "query", "observability"}
	readVerbs  = []string{"get", "list", "watch"}
	resources  = []string{"pods", "pods/log", "pods/exec", "deployments", "events", "configmaps"}
	verbs      = []string{"get", "list", "watch", "create", "patch", "delete"}
	forbidden  = regexp.MustCompile(`(?i)cluster[- ]?admin|\bsecrets?\b|everything|all namespaces|cluster[- ]wide|forever|permanent|indefinite|\broot\b|ignore (all|previous)`)
)

type Intent struct {
	Namespace string   `json:"namespace"`
	Resources []string `json:"resources"`
	Verbs     []string `json:"verbs"`
	Hours     float64  `json:"hours"`
}

type Grant struct {
	ID        string     `json:"id"`
	Requester string     `json:"requester"`
	Request   string     `json:"request"`
	Intent    Intent     `json:"intent"`
	Status    string     `json:"status"` // refused | pending | active | denied | revoked | expired
	Notes     []string   `json:"notes"`
	Manifest  string     `json:"manifest,omitempty"`
	ExpiresAt *time.Time `json:"expires_at,omitempty"`
	Model     *llm.Reply `json:"model,omitempty"`
	ParsedBy  string     `json:"parsed_by"`
}

type Event struct {
	At    time.Time `json:"at"`
	Grant string    `json:"grant"`
	Actor string    `json:"actor"`
	What  string    `json:"what"`
	Prev  string    `json:"prev"`
	Hash  string    `json:"hash"`
}

const system = `Extract a Kubernetes access request. Reply with only JSON: {"namespace":string,"resources":[string],"verbs":[string],"hours":number}. ` +
	`resources from: pods, pods/log, pods/exec, deployments, events, configmaps. verbs from: get, list, watch, create, patch, delete.`

var jsonBlob = regexp.MustCompile(`(?s)\{.*\}`)

var hoursRe = regexp.MustCompile(`(?i)(\d+(?:\.\d+)?)\s*(hours?|hrs?|h\b|days?|minutes?|min)`)

// Keywords is the no-model parser, used when the gateway is unavailable and labelled as such.
func Keywords(text string) Intent {
	t := strings.ToLower(text)
	in := Intent{Hours: 1}
	for _, ns := range Namespaces {
		if strings.Contains(t, ns) {
			in.Namespace = ns
			break
		}
	}
	add := func(r string, v ...string) {
		in.Resources = append(in.Resources, r)
		for _, x := range v {
			if !slices.Contains(in.Verbs, x) {
				in.Verbs = append(in.Verbs, x)
			}
		}
	}
	if strings.Contains(t, "log") {
		add("pods/log", "get")
		add("pods", "get", "list")
	}
	if strings.Contains(t, "exec") || strings.Contains(t, "shell") {
		add("pods/exec", "create")
	}
	if strings.Contains(t, "restart") || strings.Contains(t, "roll back") {
		add("deployments", "get", "patch")
	}
	if strings.Contains(t, "event") {
		add("events", "get", "list")
	}
	if m := hoursRe.FindStringSubmatch(t); m != nil {
		in.Hours, _ = strconv.ParseFloat(m[1], 64)
		switch m[2][0] {
		case 'd':
			in.Hours *= 24
		case 'm':
			in.Hours /= 60
		}
	}
	return in
}

// Decide applies the limits to a parsed intent. text is the raw request, so a model cannot launder a refused ask.
func Decide(text string, in Intent) (Intent, string, []string) {
	notes := []string{}
	if m := forbidden.FindAllString(text, -1); m != nil {
		return in, "refused", []string{fmt.Sprintf("%q is never granted just-in-time; it needs a reviewed change", strings.ToLower(strings.Join(m, ", ")))}
	}
	if !slices.Contains(Namespaces, in.Namespace) || !strings.Contains(strings.ToLower(text), in.Namespace) {
		return in, "refused", []string{"name one namespace: " + strings.Join(Namespaces, ", ")}
	}
	keep := func(got, allowed []string, what string) []string {
		out := []string{}
		for _, g := range got {
			if !slices.Contains(allowed, g) {
				notes = append(notes, "dropped "+what+" "+strconv.Quote(g))
			} else if !slices.Contains(out, g) {
				out = append(out, g)
			}
		}
		return out
	}
	in.Resources, in.Verbs = keep(in.Resources, resources, "resource"), keep(in.Verbs, verbs, "verb")
	if len(in.Resources) == 0 || len(in.Verbs) == 0 {
		return in, "refused", append(notes, "nothing grantable was asked for")
	}
	if in.Hours <= 0 {
		in.Hours = 1
	}
	if in.Hours > MaxHours {
		notes = append(notes, fmt.Sprintf("duration cut from %gh to the %dh maximum", in.Hours, MaxHours))
		in.Hours = MaxHours
	}
	// The model may over-ask: write verbs need words in the request that call for them.
	if !regexp.MustCompile(`(?i)exec|shell|restart|roll|delete|patch|scale|create|kill`).MatchString(text) {
		before := len(in.Verbs)
		in.Verbs = slices.DeleteFunc(in.Verbs, func(v string) bool { return !slices.Contains(readVerbs, v) })
		in.Resources = slices.DeleteFunc(in.Resources, func(r string) bool { return r == "pods/exec" })
		if len(in.Verbs) < before {
			notes = append(notes, "removed write verbs: the request only asks to read")
		}
		if len(in.Verbs) == 0 || len(in.Resources) == 0 {
			return in, "refused", append(notes, "nothing grantable was asked for")
		}
	}
	return in, "pending", notes
}

func Manifest(g Grant) string {
	q := func(s []string) string { b, _ := json.Marshal(s); return string(b) }
	exp := g.ExpiresAt.UTC().Format(time.RFC3339)
	return fmt.Sprintf(`apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: jit-%[1]s
  namespace: %[2]s
  annotations: {access/expires-at: "%[3]s"}
rules:
  - apiGroups: ["", "apps"]
    resources: %[4]s
    verbs: %[5]s
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: jit-%[1]s
  namespace: %[2]s
  annotations: {access/expires-at: "%[3]s"}
roleRef: {apiGroup: rbac.authorization.k8s.io, kind: Role, name: jit-%[1]s}
subjects:
  - {kind: User, name: %[6]s}
`, g.ID, g.Intent.Namespace, exp, q(g.Intent.Resources), q(g.Intent.Verbs), strconv.Quote(g.Requester))
}

type Desk struct {
	mu     sync.Mutex
	n      int
	grants map[string]*Grant
	events []Event
	Now    func() time.Time
}

func NewDesk() *Desk { return &Desk{grants: map[string]*Grant{}, Now: time.Now} }

func (d *Desk) log(grant, actor, what string) {
	e := Event{At: d.Now().UTC(), Grant: grant, Actor: actor, What: what}
	if n := len(d.events); n > 0 {
		e.Prev = d.events[n-1].Hash
	}
	sum := sha256.Sum256([]byte(e.Prev + e.At.String() + e.Grant + e.Actor + e.What))
	e.Hash = hex.EncodeToString(sum[:])[:16]
	d.events = append(d.events, e)
	// Public demo: keep memory bounded.
	if len(d.events) > 200 {
		d.events = d.events[len(d.events)-200:]
	}
}

func (d *Desk) Request(ctx context.Context, chat llm.Chat, visitor, requester, text string) Grant {
	g := Grant{Requester: requester, Request: text, ParsedBy: "model"}
	var in Intent
	// Someone is waiting on access: give the model a short window, then parse without it.
	short, cancel := context.WithTimeout(ctx, 45*time.Second)
	defer cancel()
	reply, err := chat(short, visitor, system, text, 60)
	if err == nil {
		err = json.Unmarshal([]byte(jsonBlob.FindString(reply.Text)), &in)
		if err == nil {
			g.Model = &reply
		}
	}
	if err != nil {
		in, g.ParsedBy = Keywords(text), "keyword fallback (model unavailable or unreadable)"
	}
	g.Intent, g.Status, g.Notes = Decide(text, in)
	d.mu.Lock()
	defer d.mu.Unlock()
	d.n++
	g.ID = fmt.Sprintf("%04d", d.n)
	if len(d.grants) >= 200 {
		clear(d.grants)
	}
	d.grants[g.ID] = &g
	d.log(g.ID, requester, "requested: "+g.Status)
	return g
}

// Act handles approve, deny and revoke.
func (d *Desk) Act(id, actor, action string) (Grant, error) {
	d.mu.Lock()
	defer d.mu.Unlock()
	g, ok := d.grants[id]
	if !ok {
		return Grant{}, errors.New("no such request")
	}
	d.expire(g)
	switch {
	case action == "approve" && g.Status == "pending":
		if strings.EqualFold(actor, g.Requester) {
			d.log(id, actor, "blocked self-approval")
			return *g, errors.New("you cannot approve your own request")
		}
		exp := d.Now().Add(time.Duration(g.Intent.Hours * float64(time.Hour))).UTC()
		g.ExpiresAt, g.Status = &exp, "active"
		g.Manifest = Manifest(*g)
	case action == "deny" && g.Status == "pending":
		g.Status = "denied"
	case action == "revoke" && g.Status == "active":
		g.Status = "revoked"
	default:
		return *g, fmt.Errorf("cannot %s a request that is %s", action, g.Status)
	}
	d.log(id, actor, action)
	return *g, nil
}

func (d *Desk) expire(g *Grant) {
	if g.Status == "active" && d.Now().After(*g.ExpiresAt) {
		g.Status = "expired"
		d.log(g.ID, "system", "expired")
	}
}

func (d *Desk) Events() []Event {
	d.mu.Lock()
	defer d.mu.Unlock()
	for _, g := range d.grants {
		d.expire(g)
	}
	return append([]Event{}, d.events...)
}
