package main

import "fmt"

// Record is one raw item as a source publishes it.
type Record struct {
	Source   string   `json:"source"`
	Seq      int      `json:"seq"`
	Kind     string   `json:"kind"`
	Target   string   `json:"target"`
	AgeDays  int      `json:"ageDays"`
	Features []string `json:"features"`
}

type SourceSpec struct {
	ID, Name   string
	CentsACall int
	PerCycle   int
	PageSize   int
}

var sourceSpecs = []SourceSpec{
	{"certs", "Certificate logs", 4, 4, 6},
	{"domains", "New domain registrations", 6, 4, 6},
	{"social", "Social account search", 25, 3, 5},
	{"apps", "App store listings", 40, 2, 4},
}

type sample struct {
	kind, target string
	age          int
	features     []string
}

var samples = map[string][]sample{
	"certs": {
		{"domain", "harb0rcu-login.com", 2, []string{"password_form", "copied_logo"}},
		{"domain", "gardenclubweekly.org", 900, nil},
		{"domain", "harborcu-secure.net", 4, []string{"password_form"}},
		{"domain", "online.harborcu.com", 2000, []string{"password_form", "copied_logo"}},
		{"domain", "harbourcu.co", 40, []string{"mail_records"}},
		{"domain", "bakery-orders.shop", 120, nil},
		{"domain", "hаrborcu.com", 1, []string{"password_form", "copied_logo"}},
		{"domain", "", 3, nil},
	},
	"domains": {
		{"domain", "HARB0RCU-login.com.", 2, []string{"mail_records"}},
		{"domain", "harborcu-rewards.info", 3, []string{"copied_logo"}},
		{"domain", "tidepoolrentals.com", 15, nil},
		{"domain", "harbor-cu-verify.com", 1, []string{"password_form", "mail_records"}},
		{"domain", "harbrocu.com", 6, nil},
		{"domain", "lighthousepress.net", 300, nil},
		{"domain", "not a domain", 1, nil},
		{"domain", "harborcu-support.help", 5, []string{"copied_logo", "mail_records"}},
	},
	"social": {
		{"account", "@harborcu_help", 3, []string{"copied_logo", "asks_for_payment"}},
		{"account", "@harborcu", 2500, []string{"copied_logo"}},
		{"account", "@harbor_photos", 700, nil},
		{"account", "@HarborCU.Support", 5, []string{"copied_logo", "asks_for_payment"}},
		{"account", "@harb0rcu_giveaway", 2, []string{"asks_for_payment"}},
		{"account", "@sailingdaily", 1200, nil},
	},
	"apps": {
		{"app", "Harbor CU Mobile Plus", 6, []string{"copied_logo", "password_form"}},
		{"app", "Harbor Tide Times", 800, nil},
		{"app", "HarborCU Rewards Wallet", 9, []string{"copied_logo"}},
		{"app", "Marina Parking", 400, nil},
	},
}

// publish returns the record a source holds at position seq. The same position always gives
// the same record, so a checkpoint can be replayed safely.
func publish(source string, seq int) Record {
	list := samples[source]
	s := list[seq%len(list)]
	target := s.target
	if round := seq / len(list); round > 0 && target != "" {
		target = variant(s, round)
	}
	return Record{Source: source, Seq: seq, Kind: s.kind, Target: target, AgeDays: s.age, Features: s.features}
}

// variant gives later rounds fresh names for hostile samples, so campaigns keep growing
// while ordinary sites and the official ones repeat and are dropped as duplicates.
func variant(s sample, round int) string {
	if len(s.features) == 0 || s.age > 365 {
		return s.target
	}
	switch s.kind {
	case "domain":
		return fmt.Sprintf("%d.%s", round, s.target)
	case "account":
		return fmt.Sprintf("%s%d", s.target, round)
	}
	return fmt.Sprintf("%s %d", s.target, round+1)
}
