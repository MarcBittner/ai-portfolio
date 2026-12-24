// Package removal decides when an old key may go. The gate, the CLI and the live fleet all use it.
package removal

import (
	"fmt"
	"time"
)

// Use is one sensor known to hold the old key. A zero time means "never seen".
type Use struct {
	Sensor      string
	Customer    string
	OldLastUsed time.Time
	NewLastUsed time.Time
	Interval    time.Duration
}

type Blocker struct {
	Sensor      string    `json:"sensor"`
	Customer    string    `json:"customer"`
	Code        string    `json:"code"`
	Reason      string    `json:"reason"`
	OldLastUsed time.Time `json:"old_last_used,omitzero"`
	NewLastUsed time.Time `json:"new_last_used,omitzero"`
}

// Blockers lists why one key cannot be removed yet. uses holds every sensor known to hold that key.
func Blockers(now time.Time, uses []Use) []Blocker {
	var longest time.Duration
	for _, u := range uses {
		longest = max(longest, u.Interval)
	}
	var out []Blocker
	for _, u := range uses {
		last := u.OldLastUsed
		if u.NewLastUsed.After(last) {
			last = u.NewLastUsed
		}
		code, reason := "", ""
		switch {
		case u.Interval <= 0:
			code, reason = "no_interval", "Its check-in interval is not known, so no waiting time can be named."
		case last.IsZero():
			code, reason = "silent", "It was never heard from. Silence is not proof."
		case now.Sub(last) > u.Interval && u.NewLastUsed.IsZero():
			code, reason = "silent", fmt.Sprintf("Silent for %s, and the old key is all it has. Silence is not proof.", Short(now.Sub(last)))
		case now.Sub(last) > u.Interval:
			code, reason = "silent", fmt.Sprintf("It has the new key but has been silent for %s. Silence is not proof.", Short(now.Sub(last)))
		case u.NewLastUsed.IsZero():
			code, reason = "not_moved", fmt.Sprintf("It has not used the new key yet. It last sent with the old one %s ago and checks in every %s.", Short(now.Sub(u.OldLastUsed)), Short(u.Interval))
		case u.OldLastUsed.After(u.NewLastUsed):
			code, reason = "went_back", fmt.Sprintf("It used the new key and then the old one again, %s ago.", Short(now.Sub(u.OldLastUsed)))
		case !u.OldLastUsed.IsZero() && now.Sub(u.OldLastUsed) <= longest:
			code, reason = "old_key_recent", fmt.Sprintf("It has moved, but the old key was used %s ago. Wait until that is more than %s.", Short(now.Sub(u.OldLastUsed)), Short(longest))
		default:
			continue
		}
		out = append(out, Blocker{u.Sensor, u.Customer, code, reason, u.OldLastUsed, u.NewLastUsed})
	}
	return out
}

func Short(d time.Duration) string {
	d = max(d, 0)
	switch {
	case d < 2*time.Minute:
		return fmt.Sprintf("%d s", int(d.Seconds()))
	case d < 2*time.Hour:
		return fmt.Sprintf("%d min", int(d.Minutes()))
	case d < 48*time.Hour:
		return fmt.Sprintf("%d h", int(d.Hours()))
	}
	return fmt.Sprintf("%d days", int(d.Hours()/24))
}
