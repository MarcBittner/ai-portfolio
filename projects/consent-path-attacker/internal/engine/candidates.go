package engine

import (
	"math/bits"
	"slices"
	"strings"

	"consentpath/internal/openapi"
	"consentpath/internal/rules"
)

const maxChoices = 64

type arg struct {
	key string
	val Value
}

// candidates lists every call that can be made next: each call, as each person, with values seen so far.
func (w *world) candidates(keep func(call, who string) bool) []Step {
	var out []Step
	for _, op := range w.e.Doc.Ops {
		if op.ID == w.e.Rules.Judge.StartedBy && len(w.subjects) >= 2 {
			continue
		}
		for _, a := range w.e.Actors {
			if keep != nil && !keep(op.ID, a.ID) {
				continue
			}
			for _, s := range w.stepsFor(op, a) {
				if !w.pointless(s) {
					out = append(out, s)
				}
			}
		}
	}
	for i, r := range w.steps {
		if a := w.e.actors[r.step.Who]; r.ex.ok() && r.step.Again == nil && a.Signs != nil {
			if who := w.e.stranger(); who != "" {
				out = append(out, Step{Who: who, Call: r.step.Call, Again: &i})
			}
		}
	}
	return out
}

// pointless leaves out calls that touch one of two subjects that never met. The same
// calls were already tried without the other subject, and the result cannot differ.
func (w *world) pointless(s Step) bool {
	if len(w.subjects) < 2 || w.mixed {
		return false
	}
	return bits.OnesCount(w.reach(s)) < 2
}

func (w *world) reach(s Step) (mask uint) {
	add := func(src *Source) {
		if src != nil && src.Step < len(w.steps) {
			mask |= w.steps[src.Step].touches
		}
	}
	add(s.Cred)
	for _, v := range s.Args {
		add(v.From)
		add(v.Mail)
	}
	if s.Again != nil {
		mask |= w.steps[*s.Again].touches
	}
	return mask
}

// stranger is somebody who holds no key at all.
func (e *Engine) stranger() string {
	for _, a := range e.Actors {
		if len(a.Headers) == 0 && a.Signs == nil && a.Mailbox == nil {
			return a.ID
		}
	}
	return ""
}

// found lists the distinct values earlier answers gave for an output, newest first.
func (w *world) found(call, output string, seen map[string]bool) []Source {
	var out []Source
	for i := len(w.steps) - 1; i >= 0; i-- {
		if w.steps[i].step.Call != call || w.steps[i].step.Again != nil {
			continue
		}
		src := Source{i, output}
		if v := w.value(src); v != nil && !seen[text(v)] {
			seen[text(v)] = true
			out = append(out, src)
		}
	}
	return out
}

func (w *world) stepsFor(op *openapi.Op, a *rules.Actor) []Step {
	creds := []*Source{nil}
	needsCred := false
	for _, h := range a.Headers {
		if c := rules.Credential(h); c != nil {
			needsCred = true
			for _, s := range w.found(c.Call, "body:"+c.Field, map[string]bool{}) {
				creds = append(creds, &s)
			}
		}
	}
	var out []Step
	for _, cred := range creds {
		if needsCred && cred == nil && a.Mailbox == nil {
			continue
		}
		for _, args := range w.choices(op, a, cred) {
			s := Step{Who: a.ID, Call: op.ID, Cred: cred, Args: map[string]Value{}}
			mail := false
			for _, x := range args {
				s.Args[x.key] = x.val
				mail = mail || x.val.Mail != nil
			}
			// Without a page and without a mail this person is nobody.
			if needsCred && cred == nil && !mail {
				continue
			}
			out = append(out, s)
		}
	}
	return out
}

func (w *world) choices(op *openapi.Op, a *rules.Actor, cred *Source) [][]arg {
	all := [][]arg{nil}
	for _, in := range op.Inputs {
		if w.e.signingHeader(in) {
			continue
		}
		var opts []Value
		for _, src := range w.sources(op.ID, in) {
			opts = append(opts, Value{From: &src})
		}
		if a.Mailbox != nil && cred == nil && in.Name() == a.Mailbox.Gives {
			seen := map[string]bool{}
			for _, ed := range w.e.mail[a.ID] {
				for _, src := range w.found(ed.From, ed.Output, seen) {
					opts = append(opts, Value{Mail: &src})
				}
			}
		}
		if len(w.e.edges[op.ID+"|"+in.Key()]) == 0 {
			lits := in.Examples
			if len(lits) == 0 {
				lits = in.Enum
			}
			for _, x := range lits {
				opts = append(opts, Value{Lit: x})
			}
		}
		if len(opts) == 0 && in.Required && in.In != "header" {
			return nil
		}
		var next [][]arg
		for _, have := range all {
			if !in.Required || len(opts) == 0 {
				next = append(next, have)
			}
			for _, v := range opts {
				next = append(next, append(have[:len(have):len(have)], arg{in.Key(), v}))
			}
		}
		all = next[:min(len(next), maxChoices)]
	}
	return all
}

func (w *world) sources(call string, in openapi.Input) []Source {
	var out []Source
	seen := map[string]bool{}
	for _, ed := range w.e.edges[call+"|"+in.Key()] {
		out = append(out, w.found(ed.From, ed.Output, seen)...)
	}
	return out
}

func (e *Engine) signingHeader(in openapi.Input) bool {
	return in.In == "header" && slices.ContainsFunc(e.Actors, func(a *rules.Actor) bool {
		return a.Signs != nil && (strings.EqualFold(in.Path, a.Signs.SignatureHeader) || strings.EqualFold(in.Path, a.Signs.TimeHeader))
	})
}
