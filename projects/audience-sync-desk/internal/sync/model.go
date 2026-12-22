// Package sync evaluates an audience over invented first-party data and syncs it to a simulated ad channel.
package sync

import "fmt"

type Contact struct {
	ID            string
	Email         bool
	MobileAdID    bool
	LastPurchase  int // days ago, -1 if never
	CartAbandoned int // days ago, -1 if never
	Consented     bool
}

type Condition struct {
	Label string
	Match func(Contact) bool
}

type Audience struct {
	ID         string
	Name       string
	Conditions []Condition
	// Narrow is the rule after the marketer edits it in the middle of a sync.
	Narrow Condition
}

type Destination struct {
	ID      string
	Name    string
	IDType  string
	Accepts func(Contact) bool
}

var consented = Condition{"Has marketing consent", func(c Contact) bool { return c.Consented }}

func within(days, limit int) bool { return days >= 0 && days <= limit }

var Audiences = []Audience{
	{
		ID: "recent-buyers", Name: "Bought in the last 90 days",
		Conditions: []Condition{{"Purchase event in last 90 days", func(c Contact) bool { return within(c.LastPurchase, 90) }}, consented},
		Narrow:     Condition{"Purchase event in last 60 days", func(c Contact) bool { return within(c.LastPurchase, 60) }},
	},
	{
		ID: "cart-abandoners", Name: "Left a cart in the last 14 days",
		Conditions: []Condition{{"Cart abandoned in last 14 days", func(c Contact) bool { return within(c.CartAbandoned, 14) }}, consented},
		Narrow:     Condition{"Cart abandoned in last 7 days", func(c Contact) bool { return within(c.CartAbandoned, 7) }},
	},
	{
		ID: "lapsed", Name: "Lapsed customers (no purchase in 120 days)",
		Conditions: []Condition{{"Last purchase more than 120 days ago", func(c Contact) bool { return c.LastPurchase > 120 }}, consented},
		Narrow:     Condition{"Last purchase more than 180 days ago", func(c Contact) bool { return c.LastPurchase > 180 }},
	},
}

var Destinations = []Destination{
	{"social", "Social network custom audience", "hashed email", func(c Contact) bool { return c.Email }},
	{"dsp", "Programmatic bidder segment", "mobile ad ID", func(c Contact) bool { return c.MobileAdID }},
	{"email", "Email service list", "email address", func(c Contact) bool { return c.Email }},
}

const ContactCount = 12000

// Contacts is deterministic, so every run and test sees the same CRM.
func Contacts() []Contact {
	seed := uint64(20261)
	next := func(n int) int {
		seed = seed*6364136223846793005 + 1442695040888963407
		return int((seed >> 33) % uint64(n))
	}
	out := make([]Contact, ContactCount)
	for i := range out {
		c := Contact{ID: fmt.Sprintf("crm-%05d", i+1), LastPurchase: -1, CartAbandoned: -1}
		c.Email = next(100) < 92
		c.MobileAdID = next(100) < 61
		c.Consented = next(100) < 84
		if next(100) < 78 {
			c.LastPurchase = next(365)
		}
		if next(100) < 45 {
			c.CartAbandoned = next(45)
		}
		out[i] = c
	}
	return out
}

type Step struct {
	Label string `json:"label"`
	Left  int    `json:"left"`
}

// Evaluate applies the rule one condition at a time and reports how many contacts survive each.
func Evaluate(contacts []Contact, conds []Condition, d Destination) ([]string, []Step) {
	steps := []Step{{"Contacts in CRM and events", len(contacts)}}
	left := contacts
	apply := func(label string, keep func(Contact) bool) {
		var next []Contact
		for _, c := range left {
			if keep(c) {
				next = append(next, c)
			}
		}
		left = next
		steps = append(steps, Step{label, len(left)})
	}
	for _, c := range conds {
		apply(c.Label, c.Match)
	}
	apply("Has a "+d.IDType+" for this channel", d.Accepts)
	ids := make([]string, len(left))
	for i, c := range left {
		ids[i] = c.ID
	}
	return ids, steps
}
