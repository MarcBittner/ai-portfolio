// Package rules reads the file of rules that must never break, and the file of people who make calls.
package rules

import (
	"os"
	"regexp"
	"slices"
	"strings"

	"gopkg.in/yaml.v3"

	"consentpath/internal/openapi"
)

const (
	Needs         = "needs"
	Once          = "once"
	Final         = "final"
	OneCustomer   = "one_customer"
	ServerDecides = "server_decides"
)

var Kinds = []string{Needs, Once, Final, OneCustomer, ServerDecides}

type File struct {
	Judge    Judge
	Rules    []*Rule
	Everyday []Everyday
}

// Judge says how the state of the service is read, independently of the attack.
type Judge struct {
	Subject, StartedBy, Name, Read       string
	EventsCall, EventsList, Order, TypeF string
}

type Event struct {
	Type string         `json:"event"`
	With map[string]any `json:"with,omitempty"`
	Same string         `json:"same,omitempty"`
}

type Rule struct {
	ID              string   `json:"id"`
	Kind            string   `json:"kind"`
	Text            string   `json:"rule"`
	Broken          string   `json:"broken"`
	BrokenElsewhere string   `json:"broken_elsewhere,omitempty"`
	Calls           []string `json:"calls"`
	Suggested       bool     `json:"suggested,omitempty"`

	WhenRead       map[string]any `json:"when_read,omitempty"`
	When           *Event         `json:"when,omitempty"`
	Needs          *Event         `json:"needs,omitempty"`
	Unless         *Event         `json:"unless,omitempty"`
	Event          string         `json:"event,omitempty"`
	Per            string         `json:"per,omitempty"`
	After          *Event         `json:"after,omitempty"`
	Never          *Event         `json:"never,omitempty"`
	NeverConfirmed map[string]any `json:"never_confirmed,omitempty"`
	ConfirmedBy    *Event         `json:"confirmed_by,omitempty"`
	Field          string         `json:"field,omitempty"`
	Read           map[string]any `json:"read,omitempty"`
	RecordedBy     *Event         `json:"recorded_by,omitempty"`
}

type Everyday struct {
	Name  string
	Steps []EverydayStep
	Then  map[string]any
}

type EverydayStep struct {
	Who, Call string
	With      map[string]any
}

// Parse reads a rules file. Every mistake is reported with its line.
func Parse(data []byte, d *openapi.Doc) (*File, error) {
	t, err := top(data, "a rules file", "version", "judge", "rules", "everyday")
	if err != nil {
		return nil, err
	}
	f := &File{}
	if t.keys["judge"] == nil {
		return nil, at(t.node, "\"judge\" is missing")
	}
	if f.Judge, err = readJudge(t.keys["judge"], d); err != nil {
		return nil, err
	}
	if f.Rules, err = readRules(t, d); err != nil {
		return nil, err
	}
	if len(f.Rules) == 0 {
		return nil, at(t.node, "there are no rules")
	}
	f.Everyday, err = readEveryday(t, d)
	return f, err
}

// ParseSuggested reads only a list of rules, as a model writes them.
func ParseSuggested(data []byte, d *openapi.Doc) ([]*Rule, error) {
	t, err := top(data, "a rules file", "version", "rules")
	if err != nil {
		return nil, err
	}
	rs, err := readRules(t, d)
	for _, r := range rs {
		r.Suggested = true
	}
	return rs, err
}

func readJudge(n *yaml.Node, d *openapi.Doc) (j Judge, err error) {
	t, err := readTable(n, "judge", "subject", "started_by", "name", "read", "events")
	if err != nil {
		return j, err
	}
	for key, into := range map[string]*string{"subject": &j.Subject, "started_by": &j.StartedBy, "name": &j.Name, "read": &j.Read} {
		if *into, err = t.text(key, true); err != nil {
			return j, err
		}
	}
	if t.keys["events"] == nil {
		return j, at(n, "\"events\" is missing")
	}
	e, err := readTable(t.keys["events"], "events", "call", "list", "order", "type")
	if err != nil {
		return j, err
	}
	for key, into := range map[string]*string{"call": &j.EventsCall, "list": &j.EventsList, "order": &j.Order, "type": &j.TypeF} {
		if *into, err = e.text(key, true); err != nil {
			return j, err
		}
	}
	for key, id := range map[string]string{"started_by": j.StartedBy, "read": j.Read} {
		if err := knownCall(d, t.keys[key], id); err != nil {
			return j, err
		}
	}
	return j, knownCall(d, e.keys["call"], j.EventsCall)
}

var ruleID = regexp.MustCompile(`^[a-z][a-z0-9-]{1,60}$`)

var ownFields = map[string][]string{
	Needs:         {"when", "needs", "unless", "broken_elsewhere"},
	Once:          {"event", "per"},
	Final:         {"after", "never", "never_confirmed", "confirmed_by"},
	OneCustomer:   {"field"},
	ServerDecides: {"read", "recorded_by"},
}

func readRules(t table, d *openapi.Doc) ([]*Rule, error) {
	items, err := t.list("rules")
	if err != nil {
		return nil, err
	}
	var out []*Rule
	for _, n := range items {
		r, err := readRule(n, d)
		if err != nil {
			return nil, err
		}
		for _, o := range out {
			if o.ID == r.ID {
				return nil, at(n, "the rule id %q is used twice", r.ID)
			}
		}
		out = append(out, r)
	}
	return out, nil
}

func readRule(n *yaml.Node, d *openapi.Doc) (*Rule, error) {
	loose, err := readTable(n, "a rule")
	if err != nil {
		return nil, err
	}
	kind, err := loose.text("kind", true)
	if err != nil {
		return nil, err
	}
	if !slices.Contains(Kinds, kind) {
		return nil, at(loose.keys["kind"], "%q is not a kind of rule; the kinds are %s", kind, strings.Join(Kinds, ", "))
	}
	t, err := readTable(n, "a rule of kind "+kind, append([]string{"id", "kind", "rule", "broken", "calls"}, ownFields[kind]...)...)
	if err != nil {
		return nil, err
	}
	r := &Rule{Kind: kind}
	if r.ID, err = t.text("id", true); err != nil {
		return nil, err
	}
	if !ruleID.MatchString(r.ID) {
		return nil, at(t.keys["id"], "a rule id is lower case letters, digits and hyphens")
	}
	if r.Text, err = t.text("rule", true); err != nil {
		return nil, err
	}
	if r.Broken, err = t.text("broken", true); err != nil {
		return nil, err
	}
	if r.BrokenElsewhere, err = t.text("broken_elsewhere", false); err != nil {
		return nil, err
	}
	calls, err := t.list("calls")
	if err != nil {
		return nil, err
	}
	for _, c := range calls {
		if err := knownCall(d, c, c.Value); err != nil {
			return nil, err
		}
		r.Calls = append(r.Calls, c.Value)
	}
	switch kind {
	case Needs:
		err = r.needs(t)
	case Once:
		if r.Event, err = t.text("event", true); err == nil {
			r.Per, err = t.text("per", true)
		}
	case Final:
		err = r.final(t)
	case OneCustomer:
		r.Field, err = t.text("field", true)
	case ServerDecides:
		if r.Read, err = t.values("read"); err == nil && len(r.Read) == 0 {
			err = at(n, "\"read\" is missing")
		}
		if err == nil {
			r.RecordedBy, err = readEvent(t, "recorded_by", true)
		}
	}
	return r, err
}

func (r *Rule) needs(t table) (err error) {
	if t.keys["when"] == nil {
		return at(t.node, "\"when\" is missing")
	}
	w, err := readTable(t.keys["when"], "when", "read", "event", "with")
	if err != nil {
		return err
	}
	if w.keys["read"] != nil {
		r.WhenRead, err = w.values("read")
	} else {
		r.When, err = readEvent(t, "when", true)
	}
	if err != nil {
		return err
	}
	if r.Needs, err = readEvent(t, "needs", true); err != nil {
		return err
	}
	r.Unless, err = readEvent(t, "unless", false)
	return err
}

func (r *Rule) final(t table) (err error) {
	if r.After, err = readEvent(t, "after", true); err != nil {
		return err
	}
	if r.Never, err = readEvent(t, "never", false); err != nil {
		return err
	}
	if r.NeverConfirmed, err = t.values("never_confirmed"); err != nil {
		return err
	}
	if (r.Never == nil) == (len(r.NeverConfirmed) == 0) {
		return at(t.node, "a rule of kind final has either \"never\" or \"never_confirmed\"")
	}
	r.ConfirmedBy, err = readEvent(t, "confirmed_by", len(r.NeverConfirmed) > 0)
	if err == nil && r.ConfirmedBy != nil && r.ConfirmedBy.Same == "" {
		return at(t.keys["confirmed_by"], "\"same\" is missing; it names the event field that holds the ETag")
	}
	return err
}

func readEvent(t table, key string, required bool) (*Event, error) {
	n := t.keys[key]
	if n == nil {
		if required {
			return nil, at(t.node, "%q is missing", key)
		}
		return nil, nil
	}
	e, err := readTable(n, key, "event", "with", "same")
	if err != nil {
		return nil, err
	}
	out := &Event{}
	if out.Type, err = e.text("event", true); err != nil {
		return nil, err
	}
	if out.With, err = e.values("with"); err != nil {
		return nil, err
	}
	out.Same, err = e.text("same", false)
	return out, err
}

func readEveryday(t table, d *openapi.Doc) ([]Everyday, error) {
	items, err := t.list("everyday")
	if err != nil {
		return nil, err
	}
	var out []Everyday
	for _, n := range items {
		e, err := readTable(n, "an everyday path", "name", "steps", "then")
		if err != nil {
			return nil, err
		}
		var p Everyday
		if p.Name, err = e.text("name", true); err != nil {
			return nil, err
		}
		if p.Then, err = e.values("then"); err != nil {
			return nil, err
		}
		if len(p.Then) == 0 {
			return nil, at(n, "\"then\" is missing")
		}
		steps, err := e.list("steps")
		if err != nil {
			return nil, err
		}
		if p.Steps, err = readSteps(steps, d); err != nil {
			return nil, err
		}
		if len(p.Steps) == 0 {
			return nil, at(n, "\"steps\" is missing")
		}
		out = append(out, p)
	}
	return out, nil
}

func readSteps(nodes []*yaml.Node, d *openapi.Doc) ([]EverydayStep, error) {
	var out []EverydayStep
	for _, n := range nodes {
		st, err := readTable(n, "a step", "who", "call", "with")
		if err != nil {
			return nil, err
		}
		var s EverydayStep
		if s.Who, err = st.text("who", true); err != nil {
			return nil, err
		}
		if s.Call, err = st.text("call", true); err != nil {
			return nil, err
		}
		if err := knownCall(d, st.keys["call"], s.Call); err != nil {
			return nil, err
		}
		if s.With, err = st.values("with"); err != nil {
			return nil, err
		}
		out = append(out, s)
	}
	return out, nil
}

// ParseSequences reads suggested first sequences: a list of lists of steps.
func ParseSequences(data []byte, d *openapi.Doc) ([][]EverydayStep, error) {
	t, err := top(data, "a list of sequences", "version", "sequences")
	if err != nil {
		return nil, err
	}
	items, err := t.list("sequences")
	if err != nil {
		return nil, err
	}
	var out [][]EverydayStep
	for _, n := range items {
		if n.Kind != yaml.SequenceNode {
			return nil, at(n, "a sequence is a list of steps")
		}
		steps, err := readSteps(n.Content, d)
		if err != nil {
			return nil, err
		}
		if len(steps) > 0 {
			out = append(out, steps)
		}
	}
	return out, nil
}

// Uncovered lists the calls that no rule names.
func Uncovered(d *openapi.Doc, rs []*Rule) []string {
	out := []string{}
	for _, op := range d.Ops {
		if !slices.ContainsFunc(rs, func(r *Rule) bool { return slices.Contains(r.Calls, op.ID) }) {
			out = append(out, op.ID)
		}
	}
	return out
}

type Actor struct {
	ID, Name, Customer string
	Headers            map[string]string
	Mailbox            *Mailbox
	Signs              *Signs
}

// Mailbox is how a person gets something that is not in any answer of the API, such as a one-time code.
type Mailbox struct {
	Get     string
	Input   string // the name inside {} in Get
	Headers map[string]string
	Gives   string
}

type Signs struct{ Secret, SignatureHeader, TimeHeader string }

var (
	placeholder = regexp.MustCompile(`\{([^{}]+)\}`)
	envName     = regexp.MustCompile(`\$\{([A-Z][A-Z0-9_]*)\}`)
)

// Secrets maps a value read from the environment to the name it came from.
type Secrets map[string]string

func (s Secrets) expand(n *yaml.Node, text string) (string, error) {
	var bad error
	out := envName.ReplaceAllStringFunc(text, func(m string) string {
		name := m[2 : len(m)-1]
		v := os.Getenv(name)
		if v == "" {
			bad = at(n, "the environment variable %s is not set", name)
		} else {
			s[v] = name
		}
		return v
	})
	return out, bad
}

// Hide puts the variable name back wherever a secret value would show.
func (s Secrets) Hide(text string) string {
	for v, name := range s {
		text = strings.ReplaceAll(text, v, "${"+name+"}")
	}
	return text
}

func ParseActors(data []byte, d *openapi.Doc) ([]*Actor, Secrets, error) {
	secrets := Secrets{}
	t, err := top(data, "an actors file", "version", "actors")
	if err != nil {
		return nil, nil, err
	}
	items, err := t.list("actors")
	if err != nil {
		return nil, nil, err
	}
	var out []*Actor
	for _, n := range items {
		a, err := readActor(n, d, secrets)
		if err != nil {
			return nil, nil, err
		}
		for _, o := range out {
			if o.ID == a.ID {
				return nil, nil, at(n, "the actor id %q is used twice", a.ID)
			}
		}
		out = append(out, a)
	}
	if !slices.ContainsFunc(out, func(a *Actor) bool { return a.Customer != "" }) {
		return nil, nil, at(t.node, "no actor has a \"customer\"; the judge reads the service as that customer")
	}
	return out, secrets, nil
}

func (t table) headers(key string, secrets Secrets) (map[string]string, error) {
	hs, err := t.texts(key)
	if err != nil {
		return nil, err
	}
	for k, v := range hs {
		if hs[k], err = secrets.expand(t.keys[key], v); err != nil {
			return nil, err
		}
	}
	return hs, nil
}

func readActor(n *yaml.Node, d *openapi.Doc, secrets Secrets) (*Actor, error) {
	t, err := readTable(n, "an actor", "id", "name", "customer", "headers", "mailbox", "signs")
	if err != nil {
		return nil, err
	}
	a := &Actor{}
	if a.ID, err = t.text("id", true); err != nil {
		return nil, err
	}
	if !ruleID.MatchString(a.ID) {
		return nil, at(t.keys["id"], "an actor id is lower case letters, digits and hyphens")
	}
	if a.Name, err = t.text("name", true); err != nil {
		return nil, err
	}
	if a.Customer, err = t.text("customer", false); err != nil {
		return nil, err
	}
	if a.Headers, err = t.headers("headers", secrets); err != nil {
		return nil, err
	}
	for _, v := range a.Headers {
		if c := Credential(v); c != nil && d.Op(c.Call) == nil {
			return nil, at(t.keys["headers"], "the OpenAPI file has no call %q", c.Call)
		}
	}
	if m := t.keys["mailbox"]; m != nil {
		mt, err := readTable(m, "mailbox", "get", "headers", "gives")
		if err != nil {
			return nil, err
		}
		a.Mailbox = &Mailbox{}
		if a.Mailbox.Get, err = mt.text("get", true); err != nil {
			return nil, err
		}
		found := placeholder.FindStringSubmatch(a.Mailbox.Get)
		if found == nil || !strings.HasPrefix(a.Mailbox.Get, "/") {
			return nil, at(mt.keys["get"], "\"get\" is a path with one {value} in it")
		}
		a.Mailbox.Input = found[1]
		if a.Mailbox.Headers, err = mt.headers("headers", secrets); err != nil {
			return nil, err
		}
		if a.Mailbox.Gives, err = mt.text("gives", true); err != nil {
			return nil, err
		}
	}
	if s := t.keys["signs"]; s != nil {
		st, err := readTable(s, "signs", "secret", "signature_header", "time_header")
		if err != nil {
			return nil, err
		}
		a.Signs = &Signs{}
		for key, into := range map[string]*string{"secret": &a.Signs.Secret, "signature_header": &a.Signs.SignatureHeader, "time_header": &a.Signs.TimeHeader} {
			if *into, err = st.text(key, true); err != nil {
				return nil, err
			}
		}
		if a.Signs.Secret, err = secrets.expand(s, a.Signs.Secret); err != nil {
			return nil, err
		}
	}
	return a, nil
}

// Cred is a header value that comes from an earlier answer: "Bearer {startSession.page_token}".
type Cred struct{ Before, Call, Field, After string }

func Credential(header string) *Cred {
	loc := placeholder.FindStringSubmatchIndex(header)
	if loc == nil {
		return nil
	}
	call, field, ok := strings.Cut(header[loc[2]:loc[3]], ".")
	if !ok {
		return nil
	}
	return &Cred{header[:loc[0]], call, field, header[loc[1]:]}
}
