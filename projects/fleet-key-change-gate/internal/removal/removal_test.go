package removal

import (
	"strings"
	"testing"
	"time"
)

var now = time.Date(2026, 3, 2, 12, 0, 0, 0, time.UTC)

func ago(s int) time.Time { return now.Add(-time.Duration(s) * time.Second) }

func use(name string, oldAgo, newAgo, interval int) Use {
	u := Use{Sensor: name, Customer: "Acorn", Interval: time.Duration(interval) * time.Second}
	if oldAgo >= 0 {
		u.OldLastUsed = ago(oldAgo)
	}
	if newAgo >= 0 {
		u.NewLastUsed = ago(newAgo)
	}
	return u
}

func TestRemoval(t *testing.T) {
	cases := []struct {
		name  string
		uses  []Use
		codes string
	}{
		{"every holder moved and the old key rested", []Use{use("a", 20, 1, 10), use("b", 16, 2, 8)}, ""},
		{"one never sent with the new key", []Use{use("a", 20, 1, 10), use("b", 1, -1, 8)}, "b:not_moved"},
		{"old key used within the interval", []Use{use("a", 9, 1, 10)}, "a:old_key_recent"},
		{"exactly at the interval is still too early", []Use{use("a", 10, 1, 10)}, "a:old_key_recent"},
		{"the longest interval of all holders counts, not its own", []Use{use("a", 20, 1, 60), use("b", 20, 1, 5)}, "a:old_key_recent b:old_key_recent"},
		{"silent on the old key: silence is not proof", []Use{use("a", 3600, -1, 10)}, "a:silent"},
		{"moved, then went silent", []Use{use("a", 3600, 1800, 10)}, "a:silent"},
		{"went back to the old key", []Use{use("a", 12, 13, 14)}, "a:went_back"},
		{"never heard of", []Use{use("a", -1, -1, 10)}, "a:silent"},
		{"no interval known", []Use{use("a", 3600, 1, 0)}, "a:no_interval"},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			var got []string
			for _, b := range Blockers(now, c.uses) {
				got = append(got, b.Sensor+":"+b.Code)
				if b.Reason == "" {
					t.Error("blocker without a reason")
				}
			}
			if strings.Join(got, " ") != c.codes {
				t.Fatalf("got %v, want %q", got, c.codes)
			}
		})
	}
}

func TestWaitingIsNotEnoughWithoutTheNewKey(t *testing.T) {
	u := use("a", 1, -1, 10)
	for _, later := range []time.Duration{time.Minute, time.Hour, 1000 * time.Hour} {
		if len(Blockers(now.Add(later), []Use{u})) == 0 {
			t.Fatalf("accepted after %s although the sensor never used the new key", later)
		}
	}
}
