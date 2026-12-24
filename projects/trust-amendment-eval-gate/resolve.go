package main

import (
	"context"
)

const (
	latestMention = "latest-mention"
	applyOps      = "apply-ops"
	reviewGuard   = "review-guard"
)

type Pipeline struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	What string `json:"what"`
}

var pipelines = []Pipeline{
	{latestMention, "Latest mention wins", "Takes the value from the newest document that states one."},
	{applyOps, "Candidate A", "Reads each amendment as replace, substitute, delete, revoke or restate, and applies them in date order. Skips unsigned drafts."},
	{reviewGuard, "Candidate B", "The same as A, but asks a person when it cannot read a paragraph that touches a section."},
}

type Answer struct {
	Value  string `json:"value"`
	Para   string `json:"para"`
	Review bool   `json:"review"`
}

type Extraction struct {
	Answers  map[string]Answer `json:"answers"` // keyed trust/field
	ReadBy   string            `json:"readBy"`
	Rejected int               `json:"rejected"`
}

func latest(t Trust) map[string]Answer {
	out := map[string]Answer{}
	for _, f := range t.Fields {
		a := Answer{Value: none}
		for _, d := range t.Docs {
			for _, p := range d.Paras {
				if p.Section != f.Section {
					continue
				}
				if v := stated(f.Kind, p.Text); v != "" {
					a = Answer{Value: v, Para: p.ID}
				}
			}
		}
		out[f.Key] = a
	}
	return out
}

// dead lists the documents that no longer count, with the reason.
func dead(t Trust, ops map[string]Op) map[string]string {
	out := map[string]string{}
	// Newest first, so that a revocation which has itself been revoked does nothing.
	for i := len(t.Docs) - 1; i >= 0; i-- {
		d := t.Docs[i]
		if !d.Signed {
			out[d.ID] = "not signed"
		}
		if out[d.ID] != "" {
			continue
		}
		for _, p := range d.Paras {
			switch op := ops[p.ID]; op.Kind {
			case "revoke":
				for _, x := range t.Docs {
					if x.ID == op.Target {
						out[x.ID] = "revoked by the " + d.Title
					}
				}
			case "restate":
				for _, x := range t.Docs {
					if x.Dated < d.Dated && out[x.ID] == "" {
						out[x.ID] = "replaced by the restatement"
					}
				}
			}
		}
	}
	return out
}

// apply folds the ops of the live documents, oldest first. ops holds at most one per paragraph.
func apply(t Trust, ops map[string]Op, ask bool) map[string]Answer {
	out := map[string]Answer{}
	for _, f := range t.Fields {
		out[f.Key] = Answer{Value: none}
	}
	gone := dead(t, ops)
	for i, d := range t.Docs {
		if gone[d.ID] != "" {
			continue
		}
		base := i == 0
		for _, p := range d.Paras {
			if ops[p.ID].Kind == "restate" {
				base = true
				for _, f := range t.Fields {
					out[f.Key] = Answer{Value: none, Para: p.ID}
				}
			}
		}
		for _, p := range d.Paras {
			for _, f := range t.Fields {
				if p.Section != f.Section {
					continue
				}
				op, read := ops[p.ID]
				switch {
				case base:
					if v := stated(f.Kind, p.Text); v != "" {
						out[f.Key] = Answer{Value: v, Para: p.ID}
					} else if ask {
						out[f.Key] = Answer{Value: out[f.Key].Value, Para: p.ID, Review: true}
					}
				case read && op.Kind == "set":
					out[f.Key] = Answer{Value: op.Value, Para: p.ID}
				case read && op.Kind == "remove":
					out[f.Key] = Answer{Value: none, Para: p.ID}
				case !read && ask:
					out[f.Key] = Answer{Value: out[f.Key].Value, Para: p.ID, Review: true}
				}
			}
		}
	}
	return out
}

func ruleOps(t Trust) map[string]Op {
	ops := map[string]Op{}
	for _, d := range t.Docs[1:] {
		for _, p := range d.Paras {
			if op, ok := readAmendment(t, p); ok {
				ops[p.ID] = op
			}
		}
	}
	return ops
}

func extract(ctx context.Context, pipeline string, chat chatFunc) Extraction {
	x := Extraction{Answers: map[string]Answer{}, ReadBy: "Pattern match, no model"}
	ops := make([]map[string]Op, len(trusts))
	if pipeline != latestMention {
		ops, x.ReadBy, x.Rejected = readAll(ctx, chat)
	}
	for i, t := range trusts {
		var answers map[string]Answer
		if pipeline == latestMention {
			answers = latest(t)
		} else {
			answers = apply(t, ops[i], pipeline == reviewGuard)
		}
		for k, a := range answers {
			x.Answers[t.ID+"/"+k] = a
		}
	}
	return x
}
