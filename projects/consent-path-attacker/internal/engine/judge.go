package engine

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/url"
	"slices"
	"sort"
	"strings"

	"consentpath/internal/rules"
)

type event map[string]any

func text(v any) string {
	if v == nil {
		return ""
	}
	return fmt.Sprint(v)
}

// evidence is what the service itself says about one subject after a sequence.
type evidence struct {
	read, log Exchange
	now       any
	events    []event
}

type Violation struct {
	Rule    *rules.Rule
	Subject int
	Text    string
}

type verdict struct {
	seen       []evidence
	violations []Violation
	state      string         // fingerprint
	kinds      string         // the set of event types, for ordering the search
	counts     map[string]int // events by type
	copies     string         // the last copies that callers hold, and whether they still match the service
}

var errJudge = fmt.Errorf("the judge could not read the service")

// ask builds a call of the judge: the subject's id goes into the input of that name.
func (e *Engine) ask(callID, id string, owner *rules.Actor) Exchange {
	op := e.Doc.Op(callID)
	path, query := op.Path, url.Values{}
	for _, in := range op.Inputs {
		if in.Name() == e.Rules.Judge.Subject || (in.In == "path" && in.Required) {
			if in.In == "path" {
				path = strings.ReplaceAll(path, "{"+in.Path+"}", url.PathEscape(id))
			} else if in.In == "query" {
				query.Set(in.Path, id)
			}
		}
	}
	if len(query) > 0 {
		path += "?" + query.Encode()
	}
	return Exchange{Method: op.Method, Path: path, Headers: owner.Headers}
}

// judge looks only at the service's own event list and a fresh read, both as the customer that owns the subject.
func (w *world) judge(ctx context.Context) (*verdict, error) {
	v := &verdict{counts: map[string]int{}}
	j := w.e.Rules.Judge
	for _, s := range w.subjects {
		ev := evidence{read: w.e.ask(j.Read, s.id, s.owner), log: w.e.ask(j.EventsCall, s.id, s.owner)}
		if err := w.e.send(ctx, &ev.read); err != nil {
			return nil, err
		}
		if err := w.e.send(ctx, &ev.log); err != nil {
			return nil, err
		}
		if ev.log.Status != 200 || ev.read.Status >= 500 || ev.read.Status == 401 {
			return nil, errJudge
		}
		if ev.read.Status == 200 {
			_ = json.Unmarshal([]byte(ev.read.Answer), &ev.now)
		}
		var log any
		_ = json.Unmarshal([]byte(ev.log.Answer), &log)
		list, ok := pick(log, j.EventsList).([]any)
		if !ok {
			return nil, errJudge
		}
		for _, x := range list {
			if m, ok := x.(map[string]any); ok {
				ev.events = append(ev.events, m)
				v.counts[text(m[j.TypeF])]++
			}
		}
		sort.SliceStable(ev.events, func(a, b int) bool {
			x, _ := ev.events[a][j.Order].(float64)
			y, _ := ev.events[b][j.Order].(float64)
			return x < y
		})
		v.seen = append(v.seen, ev)
	}
	for _, r := range w.e.Rules.Rules {
		for i := range v.seen {
			if msg := w.check(r, i, v.seen); msg != "" {
				v.violations = append(v.violations, Violation{r, i, msg})
			}
		}
	}
	w.fingerprint(v)
	return v, nil
}

func holds(body any, want map[string]any) bool {
	if body == nil || len(want) == 0 {
		return false
	}
	for path, x := range want {
		if text(pick(body, path)) != text(x) {
			return false
		}
	}
	return true
}

func (e *Engine) is(ev event, want *rules.Event) bool {
	if text(ev[e.Rules.Judge.TypeF]) != want.Type {
		return false
	}
	for k, x := range want.With {
		if text(ev[k]) != text(x) {
			return false
		}
	}
	return true
}

func same(a, b event, field string) bool {
	return field == "" || (a[field] != nil && text(a[field]) == text(b[field]))
}

// granted reports an event that was not taken back later.
func (e *Engine) granted(events []event, want, unless *rules.Event) bool {
	for i, ev := range events {
		if !e.is(ev, want) {
			continue
		}
		back := unless != nil && slices.ContainsFunc(events[i+1:], func(l event) bool { return e.is(l, unless) && same(ev, l, unless.Same) })
		if !back {
			return true
		}
	}
	return false
}

func (w *world) check(r *rules.Rule, i int, all []evidence) string {
	e, me := w.e, all[i]
	say := func(msg string, more ...string) string {
		return strings.NewReplacer(append([]string{"{child}", w.subjects[i].label}, more...)...).Replace(msg)
	}
	switch r.Kind {
	case rules.Needs:
		if r.When != nil {
			for n, ev := range me.events {
				if e.is(ev, r.When) && !slices.ContainsFunc(me.events[:n], func(p event) bool { return e.is(p, r.Needs) && same(ev, p, r.Needs.Same) }) {
					return say(r.Broken)
				}
			}
			return ""
		}
		if !holds(me.now, r.WhenRead) || e.granted(me.events, r.Needs, r.Unless) {
			return ""
		}
		for o := range all {
			if o != i && r.BrokenElsewhere != "" && e.granted(all[o].events, r.Needs, r.Unless) {
				return say(r.BrokenElsewhere, "{other}", w.subjects[o].label)
			}
		}
		return say(r.Broken)
	case rules.Once:
		times := map[string]int{}
		for _, ev := range me.events {
			if text(ev[e.Rules.Judge.TypeF]) == r.Event && ev[r.Per] != nil {
				if times[text(ev[r.Per])]++; times[text(ev[r.Per])] > 1 {
					return say(r.Broken, "{times}", text(times[text(ev[r.Per])]))
				}
			}
		}
	case rules.Final:
		for n, ev := range me.events {
			if !e.is(ev, r.After) {
				continue
			}
			for _, later := range me.events[n+1:] {
				if r.Never != nil && e.is(later, r.Never) && same(ev, later, r.Never.Same) {
					return say(r.Broken)
				}
				if r.ConfirmedBy != nil && e.is(later, r.ConfirmedBy) &&
					holds(w.copyWithTag(text(later[r.ConfirmedBy.Same])), r.NeverConfirmed) && !holds(me.now, r.NeverConfirmed) {
					return say(r.Broken)
				}
			}
		}
	case rules.OneCustomer:
		owner := w.subjects[i].owner
		for _, ev := range me.events {
			if c := text(ev[r.Field]); c != "" && c != owner.Customer {
				return say(r.Broken, "{owner}", owner.Name, "{intruder}", e.customerName(c))
			}
		}
	case rules.ServerDecides:
		if holds(me.now, r.Read) && !slices.ContainsFunc(me.events, func(ev event) bool { return e.is(ev, r.RecordedBy) }) {
			return say(r.Broken)
		}
	}
	return ""
}

func (e *Engine) customerName(id string) string {
	for _, a := range e.Actors {
		if a.Customer == id {
			return a.Name
		}
	}
	return id
}

// copyWithTag is the body the service sent with this ETag.
func (w *world) copyWithTag(tag string) any {
	for _, r := range w.steps {
		if r.ex.Status == 200 && r.ex.ETag == tag && tag != "" {
			return r.answer
		}
	}
	return nil
}

// shape lists the plain values of an answer without the ids, which differ in every run.
func (w *world) shape(v any) string {
	raw, _ := json.Marshal(v)
	s := string(raw)
	for i, sub := range w.subjects {
		s = strings.ReplaceAll(s, sub.id, fmt.Sprintf("#%d", i))
	}
	return s
}

func (w *world) fingerprint(v *verdict) {
	j := w.e.Rules.Judge
	h := sha256.New()
	kinds := map[string]bool{}
	for i, ev := range v.seen {
		// Two objects in the same condition count as one: a second unused code opens nothing new.
		types, objects := map[string]bool{}, map[string]string{}
		for _, x := range ev.events {
			t := text(x[j.TypeF])
			for k, id := range x {
				if strings.HasSuffix(k, "_id") && k != j.Subject {
					objects[k+text(id)] = k + "=" + t
				}
			}
			// Reads are told apart by the copies they leave with the caller, below.
			if !strings.HasSuffix(t, ".read") {
				types[t], kinds[t] = true, true
			}
		}
		owner := "same"
		if w.subjects[i].owner != w.subjects[0].owner {
			owner = "other"
		}
		held, copied := w.held(i)
		fmt.Fprintln(h, i, owner, ev.read.Status, w.shape(ev.now), sorted(types), values(objects), held, copied)
		v.copies += fmt.Sprintln(copied, copied == w.shape(ev.now))
	}
	v.state, v.kinds = hex.EncodeToString(h.Sum(nil)[:12]), strings.Join(sorted(kinds), " ")
}

// held says which reusable things the callers got for one subject: page tokens, and the last copy with a tag.
func (w *world) held(i int) (tokens []string, copied string) {
	have := map[string]bool{}
	for _, r := range w.steps {
		if !r.ex.ok() || r.touches&(1<<i) == 0 {
			continue
		}
		if r.ex.Status == 200 && r.ex.ETag != "" {
			copied = w.shape(r.answer)
		}
		for _, a := range w.e.Actors {
			for _, head := range a.Headers {
				if c := rules.Credential(head); c != nil && c.Call == r.step.Call && pick(r.answer, c.Field) != nil {
					have[c.Call+"."+c.Field] = true
				}
			}
		}
	}
	return sorted(have), copied
}

func sorted(set map[string]bool) []string {
	out := make([]string, 0, len(set))
	for k := range set {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}

func values(m map[string]string) []string {
	set := map[string]bool{}
	for _, v := range m {
		set[v] = true
	}
	return sorted(set)
}
