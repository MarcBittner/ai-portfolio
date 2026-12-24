package graph

import (
	"context"
	"errors"
	"fmt"
	"slices"
	"strconv"
	"time"

	"signoffdesk/plan"
	"signoffdesk/store"
)

var errNotFound = store.ErrNoPlan

type roomKey struct{}

// WithRoom marks the request with the visitor's own copy of the data.
func WithRoom(ctx context.Context, room string) context.Context {
	return context.WithValue(ctx, roomKey{}, room)
}

func Room(ctx context.Context) string { s, _ := ctx.Value(roomKey{}).(string); return s }

func planNumber(id string) (int64, error) { return strconv.ParseInt(id, 10, 64) }

func knownRole(s string) bool {
	return s == plan.ModelLead || slices.ContainsFunc(plan.Sections, func(x plan.Section) bool { return x.Lead == s })
}

func when(t time.Time) *time.Time {
	if t.IsZero() {
		return nil
	}
	return &t
}

func (r *Resolver) plans(ctx context.Context) ([]*Plan, error) {
	l, err := r.Store.List(ctx, Room(ctx))
	out := []*Plan{}
	for _, p := range l {
		out = append(out, planView(p))
	}
	return out, err
}

func decision(p *store.Plan, err error) (DecisionResult, error) {
	var no store.Refusal
	if errors.As(err, &no) {
		return Refused{Reasons: no.Reasons}, nil
	}
	if err != nil {
		return nil, err
	}
	return PlanUpdated{Plan: *planView(p)}, nil
}

func checkViews(rs []plan.Result) []*Check {
	out := []*Check{}
	for _, r := range rs {
		c := &Check{CheckID: r.Check.ID, Title: r.Check.Title, Rule: r.Check.Rule, Outcome: Outcome(r.Outcome), Detail: r.Detail, Reads: []string{}}
		for _, id := range r.Reads {
			q, _ := plan.FindQuestion(id)
			c.Reads = append(c.Reads, q.Label)
		}
		out = append(out, c)
	}
	return out
}

func sectionName(id string) string { s, _ := plan.FindSection(id); return s.Name }

func planView(p *store.Plan) *Plan {
	a, bases := p.Values(), p.Bases()
	v := &Plan{ID: strconv.FormatInt(p.ID, 10), Name: p.Name, About: p.About, Revision: p.Revision, Ready: true, Events: []*Event{}, Packages: []*ClearancePackage{}}
	readBy := map[string][]string{}
	for _, s := range plan.Sections {
		for id := range plan.BasisOf(a, s.ID) {
			if q, _ := plan.FindQuestion(id); q.Section != s.ID {
				readBy[id] = append(readBy[id], s.Name)
			}
		}
	}
	for _, s := range plan.Sections {
		st := plan.Assess(a, s.ID, bases[s.ID])
		x := &Section{
			ID: v.ID + ":" + s.ID, SectionID: s.ID, Name: s.Name, Lead: s.Lead, Status: Status(st.Status), CanSign: st.CanSign,
			Moved: []*Moved{}, Blockers: append([]string{}, st.Blockers...), Checks: checkViews(st.Checks), Answers: []*Answer{},
		}
		if g, ok := p.SignOffs[s.ID]; ok {
			x.SignedBy, x.SignedAt = &g.By, when(g.At)
		}
		for _, m := range st.Moved {
			by := p.Answers[m.Question.ID]
			x.Moved = append(x.Moved, &Moved{Label: m.Question.Label, Was: plan.Display(m.Question, m.Was), Now: plan.Display(m.Question, m.Now), ChangedBy: by.ChangedBy, ChangedAt: when(by.ChangedAt)})
		}
		for _, q := range plan.Questions {
			if q.Section == s.ID {
				x.Answers = append(x.Answers, answerView(v.ID, q, a, p.Answers[q.ID], readBy[q.ID]))
			}
		}
		v.Ready = v.Ready && st.Status == plan.Holds
		v.Sections = append(v.Sections, x)
	}
	for _, e := range p.Events {
		v.Events = append(v.Events, eventView(v.ID, e))
	}
	for _, k := range p.Packages {
		v.Packages = append(v.Packages, packageView(v.ID, k, a))
	}
	return v
}

func answerView(planID string, q plan.Question, a plan.Answers, cur store.Answer, readBy []string) *Answer {
	needed, _ := plan.Needed(a, q)
	x := &Answer{
		ID: planID + ":" + q.ID, QuestionID: q.ID, SectionID: q.Section, Label: q.Label, Hint: q.Hint, Kind: Kind(q.Kind), Options: []*Option{},
		Value: cur.Value, Display: plan.Display(q, cur.Value), Needed: needed, Revision: cur.Revision,
		ChangedBy: cur.ChangedBy, ChangedAt: when(cur.ChangedAt), ReadBy: append([]string{}, readBy...),
	}
	for _, o := range q.Options {
		x.Options = append(x.Options, &Option{Value: o.Value, Label: o.Label})
	}
	return x
}

func eventView(planID string, e store.Event) *Event {
	x := &Event{ID: fmt.Sprintf("%s:%d", planID, e.Revision), Revision: e.Revision, Kind: EventKind(e.Kind), Subject: sectionName(e.Subject), Withdrew: []string{}, By: e.By, At: e.At}
	switch e.Kind {
	case "ANSWER":
		q, _ := plan.FindQuestion(e.Subject)
		x.Subject, x.Was, x.Now = q.Label, plan.Display(q, e.Was), plan.Display(q, e.Now)
	case "PACKAGE":
		x.Subject = "Package " + e.Subject
	}
	for _, id := range e.Withdrew {
		x.Withdrew = append(x.Withdrew, sectionName(id))
	}
	return x
}

func packageView(planID string, k store.Package, now plan.Answers) *ClearancePackage {
	x := &ClearancePackage{ID: fmt.Sprintf("%s:package:%d", planID, k.Number), Number: k.Number, SentBy: k.By, SentAt: k.At, Answers: []*PackageAnswer{}, SignOffs: []*PackageSignOff{}}
	for _, q := range plan.Questions {
		was := k.Answers[q.ID]
		if was == "" && now[q.ID] == "" {
			continue
		}
		pa := &PackageAnswer{Section: sectionName(q.Section), Label: q.Label, Value: plan.Display(q, was)}
		if now[q.ID] != was {
			d := plan.Display(q, now[q.ID])
			pa.NowInPlan = &d
		}
		x.Answers = append(x.Answers, pa)
	}
	for _, g := range k.SignOffs {
		x.SignOffs = append(x.SignOffs, &PackageSignOff{Section: sectionName(g.Section), By: g.By, At: g.At})
	}
	return x
}

func impactView(im plan.Impact) ChangeImpact {
	v := ChangeImpact{
		Label: im.Question.Label, Was: plan.Display(im.Question, im.Was), Now: plan.Display(im.Question, im.Now),
		Value: im.Now, Unchanged: im.Was == im.Now,
	}
	for _, s := range im.Sections {
		v.Sections = append(v.Sections, &SectionImpact{
			SectionID: s.Section.ID, Name: s.Section.Name, Lead: s.Section.Lead, Before: Status(s.Before), After: Status(s.After),
			Reads: s.Reads, Broken: checkViews(s.Broken), Passes: checkViews(s.Passes),
		})
	}
	if im.Closest != nil {
		v.Closest = &ClosestDate{Value: im.Closest.Value, Display: plan.Display(im.Question, im.Closest.Value), Limits: checkViews(im.Closest.Limits)}
	}
	return v
}
