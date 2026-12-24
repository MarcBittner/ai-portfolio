package main

import (
	"fmt"
	"strings"
)

const (
	Public    = "public"
	Personal  = "personal"
	Sensitive = "sensitive"
	Location  = "precise-location"

	Delete     = "delete"
	Deidentify = "de-identify"
	Shred      = "destroy-key"

	maxLocationDays  = 365
	maxSensitiveDays = 365
)

type Field struct {
	Name  string `json:"name"`
	Class string `json:"class"`
}

type Spec struct {
	Name          string  `json:"name"`
	Fields        []Field `json:"fields"`
	Encrypted     bool    `json:"encrypted_per_owner"`
	RetentionDays int     `json:"retention_days"`
	OnErase       string  `json:"on_erase"`
	KeepReason    string  `json:"keep_reason,omitempty"`
}

type Finding struct {
	Rule    string `json:"rule"`
	Problem string `json:"problem"`
}

// Review applies the five rules of the privacy standard to one data store design.
func Review(s Spec) []Finding {
	out := []Finding{}
	add := func(rule, format string, a ...any) { out = append(out, Finding{rule, fmt.Sprintf(format, a...)}) }

	if len(s.Fields) == 0 {
		add("P1 classify", "no fields listed, so nothing can be classified")
	}
	personal, days := false, 0
	var secret []string
	for _, f := range s.Fields {
		switch f.Class {
		case Public:
		case Personal:
			personal = true
		case Sensitive:
			personal, days = true, maxSensitiveDays
			secret = append(secret, f.Name)
		case Location:
			personal, days = true, maxLocationDays
			secret = append(secret, f.Name)
		default:
			add("P1 classify", "field %q has no valid class", f.Name)
		}
	}
	if len(secret) > 0 && !s.Encrypted {
		add("P2 encrypt", "%s needs encryption with a key per owner", strings.Join(secret, ", "))
	}
	if s.RetentionDays <= 0 {
		add("P3 retention", "no retention period: data would be kept for ever")
	} else if days > 0 && s.RetentionDays > days {
		add("P3 retention", "%d days is over the %d day limit for location and sensitive data", s.RetentionDays, days)
	}
	if personal {
		switch s.OnErase {
		case Delete, Deidentify:
		case Shred:
			if !s.Encrypted {
				add("P4 erasure", "destroying a key erases nothing when the data is not encrypted")
			}
		default:
			add("P4 erasure", "no erasure action: a deletion request would skip this store")
		}
	}
	if s.OnErase == Deidentify && strings.TrimSpace(s.KeepReason) == "" {
		add("P5 keep reason", "keeping records after a deletion request needs a written reason")
	}
	return out
}
