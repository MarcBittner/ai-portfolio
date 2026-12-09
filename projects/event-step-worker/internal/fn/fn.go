// Package fn holds the demo workflows: an AI support agent and a batch export.
package fn

import (
	"context"
	"strings"
	"time"

	"eventstep/internal/engine"
	"eventstep/internal/llm"
)

const (
	TicketEvent = "ticket.created"
	ExportEvent = "export.requested"
)

var Labels = []string{"billing", "outage", "how-to", "other"}

// Answer is a journaled model (or rule) output and where it came from.
type Answer struct {
	Text   string `json:"text"`
	Source string `json:"source"`
}

// RuleLabel is the deterministic classifier used when no model answers usably.
func RuleLabel(text string) string {
	t := strings.ToLower(text)
	for _, k := range []struct{ label, words string }{
		{"outage", "down error 500 timeout failing stuck outage"},
		{"billing", "invoice charge refund billing payment"},
		{"how-to", "how can where docs"},
	} {
		for _, w := range strings.Fields(k.words) {
			if strings.Contains(t, w) {
				return k.label
			}
		}
	}
	return "other"
}

// ParseLabel accepts a model reply only if it names exactly one allowed label.
func ParseLabel(reply string) (string, bool) {
	t := strings.ToLower(reply)
	found := ""
	for _, l := range Labels {
		if strings.Contains(t, l) {
			if found != "" {
				return "", false
			}
			found = l
		}
	}
	return found, found != ""
}

func source(r llm.Reply) string {
	if r.Label != "" {
		return r.Label
	}
	if r.Tier != "" {
		return "gateway tier: " + r.Tier
	}
	return "gateway model"
}

// All returns the registry. chat may be nil; work is the simulated I/O time per step.
func All(chat llm.Chatter, work time.Duration) map[string]engine.Func {
	ask := func(visitor, system, user string, max int) (llm.Reply, bool) {
		if chat == nil {
			return llm.Reply{}, false
		}
		ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
		defer cancel()
		r, err := chat.Chat(ctx, system, user, visitor, max)
		return r, err == nil && r.Tier != "offline" && r.Text != ""
	}
	pause := func() { time.Sleep(work) }
	return map[string]engine.Func{
		TicketEvent: func(c *engine.Ctx) error {
			text := c.Job.Event.Data["text"]
			label := engine.Step(c, "classify", func() (Answer, error) {
				pause()
				if r, ok := ask(c.Job.Event.Data["visitor"], "Classify the support ticket. Reply with one word only: billing, outage, how-to or other.", text, 8); ok {
					if l, ok := ParseLabel(r.Text); ok {
						return Answer{l, source(r)}, nil
					}
				}
				return Answer{RuleLabel(text), "deterministic rule (no usable model answer)"}, nil
			})
			draft := engine.Step(c, "draft-reply", func() (Answer, error) {
				pause()
				if r, ok := ask(c.Job.Event.Data["visitor"], "You are a support agent. Reply to the ticket in at most two short sentences. Promise nothing you cannot know.", "Category: "+label.Text+"\nTicket: "+text, 70); ok {
					return Answer{r.Text, source(r)}, nil
				}
				return Answer{"Thanks for the report. It is filed under " + label.Text + " and a person will follow up.", "template (model unavailable)"}, nil
			})
			engine.Step(c, "send-reply", func() (bool, error) {
				pause()
				c.Effect("send-reply", "reply emailed to "+c.Job.Event.Tenant+": "+draft.Text)
				return true, nil
			})
			return nil
		},
		ExportEvent: func(c *engine.Ctx) error {
			for _, id := range []string{"read-rows", "write-file"} {
				engine.Step(c, id, func() (bool, error) {
					pause()
					return true, nil
				})
			}
			return nil
		},
	}
}
