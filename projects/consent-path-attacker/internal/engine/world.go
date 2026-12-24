// Package engine looks for an order of valid calls after which a rule is broken.
package engine

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"maps"
	"net/http"
	"net/url"
	"slices"
	"strconv"
	"strings"
	"sync/atomic"
	"time"

	"consentpath/internal/openapi"
	"consentpath/internal/plan"
	"consentpath/internal/rules"
)

// Source points at a value in the answer of an earlier step.
type Source struct {
	Step   int    `json:"step"`
	Output string `json:"output"`
}

// Value is where an argument comes from: an earlier answer, the caller's mail, or the API description.
type Value struct {
	From *Source `json:"from,omitempty"`
	Mail *Source `json:"mail,omitempty"`
	Lit  any     `json:"lit,omitempty"`
}

type Step struct {
	Who   string           `json:"who"`
	Call  string           `json:"call"`
	Cred  *Source          `json:"cred,omitempty"`
	Args  map[string]Value `json:"args,omitempty"`
	Again *int             `json:"again,omitempty"` // send the bytes of an earlier step once more
}

// Sequence is a list of steps. Together means that the last two are sent at the same moment.
type Sequence struct {
	Steps    []Step `json:"steps"`
	Together bool   `json:"together,omitempty"`
}

type Exchange struct {
	Method  string            `json:"method"`
	Path    string            `json:"path"`
	Headers map[string]string `json:"headers,omitempty"`
	Body    string            `json:"body,omitempty"`
	Status  int               `json:"status"`
	ETag    string            `json:"etag,omitempty"`
	Answer  string            `json:"answer,omitempty"`
}

func (x Exchange) ok() bool { return x.Status/100 == 2 || x.Status == 304 }

type result struct {
	step    Step
	ex      Exchange
	mail    *Exchange
	answer  any
	touches uint // one bit for each subject
	subject int  // index of the subject this step started, or -1
}

type subject struct {
	id, label string
	owner     *rules.Actor
}

// world is one run of a sequence on fresh subjects.
type world struct {
	e        *Engine
	steps    []result
	subjects []subject
	mixed    bool
}

type Config struct {
	Doc     *openapi.Doc
	Rules   *rules.File
	Actors  []*rules.Actor
	Secrets rules.Secrets
	Base    string
	Client  *http.Client
	Workers int
	Tries   int // pairs sent at once for each race
	MaxLen  int
	// MaxCalls ends a search after this many calls, for a result that does not depend on the speed of the machine.
	MaxCalls int64
	Seed     uint64
}

type Engine struct {
	Config
	graph  plan.Graph
	edges  map[string][]plan.Edge // "call|input" to its sources
	actors map[string]*rules.Actor
	mail   map[string][]plan.Edge // actor to sources of the value its mailbox needs
	calls  atomic.Int64
	broken atomic.Int64 // calls with no answer at all
	now    atomic.Pointer[[]Now]
}

// Now is one step of the sequence that is being sent at this moment.
type Now struct {
	Who    string `json:"who"`
	Call   string `json:"call"`
	Status int    `json:"status"`
}

func New(c Config) (*Engine, error) {
	if c.Workers == 0 {
		c.Workers = 4
	}
	if c.Tries == 0 {
		c.Tries = 200
	}
	if c.MaxLen == 0 {
		c.MaxLen = 6
	}
	e := &Engine{Config: c, graph: plan.Build(c.Doc), edges: map[string][]plan.Edge{}, actors: map[string]*rules.Actor{}, mail: map[string][]plan.Edge{}}
	for _, ed := range e.graph.Edges {
		k := ed.To + "|" + ed.Input
		e.edges[k] = append(e.edges[k], ed)
	}
	for _, a := range c.Actors {
		e.actors[a.ID] = a
		if a.Mailbox != nil {
			e.mail[a.ID] = plan.Sources(c.Doc, a.Mailbox.Input)
			if len(e.mail[a.ID]) == 0 {
				return nil, fmt.Errorf("no answer in the OpenAPI file gives the %q that the mailbox of %s needs", a.Mailbox.Input, a.ID)
			}
		}
	}
	for _, p := range c.Rules.Everyday {
		for _, s := range p.Steps {
			if e.actors[s.Who] == nil {
				return nil, fmt.Errorf("the everyday path %q uses %q, who is not in the actors file", p.Name, s.Who)
			}
		}
	}
	return e, nil
}

func (e *Engine) Calls() int64 { return e.calls.Load() }

func (e *Engine) newWorld() *world { return &world{e: e} }

func pick(v any, path string) any {
	if path == "" {
		return v
	}
	for _, part := range strings.Split(path, ".") {
		switch x := v.(type) {
		case map[string]any:
			v = x[part]
		case []any:
			i, err := strconv.Atoi(part)
			if err != nil || i >= len(x) {
				return nil
			}
			v = x[i]
		default:
			return nil
		}
	}
	return v
}

func (w *world) value(s Source) any {
	if s.Step >= len(w.steps) {
		return nil
	}
	r := w.steps[s.Step]
	if !r.ex.ok() {
		return nil
	}
	in, path, _ := strings.Cut(s.Output, ":")
	if in == "header" {
		if strings.EqualFold(path, "etag") && r.ex.ETag != "" {
			return r.ex.ETag
		}
		return nil
	}
	return pick(r.answer, path)
}

var errNoValue = errors.New("an earlier answer did not give the value this step needs")

type prepared struct {
	step    Step
	ex      Exchange
	mail    *Exchange
	touches uint
}

func set(body map[string]any, path string, v any) {
	parts := strings.Split(path, ".")
	for _, p := range parts[:len(parts)-1] {
		next, ok := body[p].(map[string]any)
		if !ok {
			next = map[string]any{}
			body[p] = next
		}
		body = next
	}
	body[parts[len(parts)-1]] = v
}

// prepare fills in every value of a step. Reading the mail is a real call too.
func (w *world) prepare(ctx context.Context, s Step) (prepared, error) {
	p := prepared{step: s}
	if s.Again != nil {
		if *s.Again >= len(w.steps) {
			return p, errNoValue
		}
		old := w.steps[*s.Again]
		p.ex = Exchange{Method: old.ex.Method, Path: old.ex.Path, Headers: old.ex.Headers, Body: old.ex.Body}
		p.touches = old.touches
		return p, nil
	}
	op, who := w.e.Doc.Op(s.Call), w.e.actors[s.Who]
	if op == nil || who == nil {
		return p, fmt.Errorf("unknown call %q or person %q", s.Call, s.Who)
	}
	path, query, headers, body := op.Path, url.Values{}, map[string]string{}, map[string]any{}
	hasBody := false
	for _, in := range op.Inputs {
		hasBody = hasBody || in.In == "body"
		v, given := s.Args[in.Key()]
		if !given {
			continue
		}
		x := v.Lit
		switch {
		case v.From != nil:
			x = w.value(*v.From)
			p.touches |= w.steps[min(v.From.Step, len(w.steps)-1)].touches
		case v.Mail != nil:
			mail, err := w.readMail(ctx, who, *v.Mail)
			if err != nil {
				return p, err
			}
			p.mail = &mail
			var a any
			_ = json.Unmarshal([]byte(mail.Answer), &a)
			x = pick(a, who.Mailbox.Gives)
			p.touches |= w.steps[v.Mail.Step].touches
		}
		if x == nil {
			return p, errNoValue
		}
		if in.List {
			x = []any{x}
		}
		switch in.In {
		case "path":
			path = strings.ReplaceAll(path, "{"+in.Path+"}", url.PathEscape(fmt.Sprint(x)))
		case "query":
			query.Set(in.Path, fmt.Sprint(x))
		case "header":
			headers[in.Path] = fmt.Sprint(x)
		case "body":
			set(body, in.Path, x)
		}
	}
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	for k, h := range who.Headers {
		if c := rules.Credential(h); c != nil {
			if s.Cred == nil {
				continue
			}
			v := w.value(*s.Cred)
			if v == nil {
				return p, errNoValue
			}
			p.touches |= w.steps[s.Cred.Step].touches
			h = c.Before + fmt.Sprint(v) + c.After
		}
		headers[k] = h
	}
	p.ex = Exchange{Method: op.Method, Path: path, Headers: headers}
	if hasBody {
		raw, err := json.Marshal(body)
		if err != nil {
			return p, err
		}
		p.ex.Body = string(raw)
		headers["Content-Type"] = "application/json"
	}
	if sg := who.Signs; sg != nil {
		stamp := strconv.FormatInt(time.Now().UnixMilli(), 10)
		headers[sg.TimeHeader] = stamp
		headers[sg.SignatureHeader] = signature(sg.Secret, stamp, p.ex.Body)
	}
	return p, nil
}

func signature(secret, stamp, body string) string {
	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write([]byte(stamp + "." + body))
	return hex.EncodeToString(mac.Sum(nil))
}

func (w *world) readMail(ctx context.Context, who *rules.Actor, from Source) (Exchange, error) {
	id := w.value(from)
	if id == nil || who.Mailbox == nil {
		return Exchange{}, errNoValue
	}
	x := Exchange{Method: "GET", Path: strings.Replace(who.Mailbox.Get, "{"+who.Mailbox.Input+"}", url.PathEscape(fmt.Sprint(id)), 1), Headers: who.Mailbox.Headers}
	err := w.e.send(ctx, &x)
	return x, err
}

const maxAnswer = 256 << 10

func (e *Engine) send(ctx context.Context, x *Exchange) error {
	if err := ctx.Err(); err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(ctx, x.Method, e.Base+x.Path, bytes.NewReader([]byte(x.Body)))
	if err != nil {
		return err
	}
	for k, v := range x.Headers {
		req.Header.Set(k, v)
	}
	e.calls.Add(1)
	resp, err := e.Client.Do(req)
	if err != nil {
		if ctx.Err() == nil {
			e.broken.Add(1)
		}
		return err
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(resp.Body, maxAnswer))
	if err != nil {
		return err
	}
	x.Status, x.ETag, x.Answer = resp.StatusCode, resp.Header.Get("ETag"), strings.TrimSpace(string(raw))
	return nil
}

func (w *world) take(p prepared) {
	r := result{step: p.step, ex: p.ex, mail: p.mail, touches: p.touches, subject: -1}
	if p.ex.Answer != "" {
		_ = json.Unmarshal([]byte(p.ex.Answer), &r.answer)
	}
	if p.ex.ok() {
		if p.step.Call == w.e.Rules.Judge.StartedBy && p.step.Again == nil {
			if id := pick(r.answer, w.e.Rules.Judge.Subject); id != nil {
				r.subject = len(w.subjects)
				r.touches |= 1 << r.subject
				label := w.e.Rules.Judge.Name + " " + string(rune('A'+r.subject%26))
				w.subjects = append(w.subjects, subject{fmt.Sprint(id), label, w.e.actors[p.step.Who]})
			}
		}
		if r.touches&(r.touches-1) != 0 {
			w.mixed = true
		}
	}
	w.steps = append(w.steps, r)
}

func (w *world) run(ctx context.Context, s Step) (result, error) {
	p, err := w.prepare(ctx, s)
	if err != nil {
		return result{}, err
	}
	if err := w.e.send(ctx, &p.ex); err != nil {
		return result{}, err
	}
	w.take(p)
	w.show()
	return w.steps[len(w.steps)-1], nil
}

func (w *world) show() {
	now := make([]Now, 0, len(w.steps))
	for _, r := range w.steps[max(0, len(w.steps)-6):] {
		now = append(now, Now{w.who(r.step), r.step.Call, r.ex.Status})
	}
	w.e.now.Store(&now)
}

// who names the caller, and the child it speaks for if its key came from that child's session.
func (w *world) who(s Step) string {
	a := w.e.actors[s.Who]
	if s.Cred != nil && s.Cred.Step < len(w.steps) {
		if i := w.steps[s.Cred.Step].subject; i >= 0 {
			return w.subjects[i].label
		}
	}
	return a.Name
}

// runTogether prepares two steps, lets both go at the same moment and waits for both answers.
func (w *world) runTogether(ctx context.Context, a, b Step) error {
	pa, err := w.prepare(ctx, a)
	if err != nil {
		return err
	}
	pb, err := w.prepare(ctx, b)
	if err != nil {
		return err
	}
	barrier, errs := make(chan struct{}), make(chan error, 2)
	for _, p := range []*prepared{&pa, &pb} {
		go func() {
			<-barrier
			errs <- w.e.send(ctx, &p.ex)
		}()
	}
	close(barrier)
	if err := errors.Join(<-errs, <-errs); err != nil {
		return err
	}
	w.take(pa)
	w.take(pb)
	w.show()
	return nil
}

func (w *world) sequence() Sequence {
	s := Sequence{}
	for _, r := range w.steps {
		s.Steps = append(s.Steps, r.step)
	}
	return s
}

func cloneStep(s Step) Step {
	s.Args = maps.Clone(s.Args)
	return s
}

func cloneSteps(in []Step) []Step {
	out := slices.Clone(in)
	for i := range out {
		out[i] = cloneStep(out[i])
	}
	return out
}
