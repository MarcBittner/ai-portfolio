// Package estate checks services and their dependencies against a recovery standard.
package estate

import (
	"fmt"
	"slices"
	"sort"
	"strings"
)

type Location struct {
	ID   string `json:"id"`
	Name string `json:"name"`
}

type Component struct {
	ID              string `json:"id"`
	Name            string `json:"name"`
	Kind            string `json:"kind"`
	Location        string `json:"location"`
	Replica         string `json:"replica"`
	ZoneRedundant   bool   `json:"zoneRedundant"`
	FailoverMinutes int    `json:"failoverMinutes"`
	RestoreMinutes  int    `json:"restoreMinutes"`
	BackupMinutes   int    `json:"backupMinutes"` // 0: holds no data
	TestedDaysAgo   int    `json:"testedDaysAgo"` // -1: never
}

type Service struct {
	ID    string   `json:"id"`
	Name  string   `json:"name"`
	Tier  int      `json:"tier"`
	Owner string   `json:"owner"`
	Needs []string `json:"needs"`
}

type Estate struct {
	Locations  []Location  `json:"locations"`
	Components []Component `json:"components"`
	Services   []Service   `json:"services"`
}

type Target struct {
	Tier          int  `json:"tier"`
	RTOMinutes    int  `json:"rtoMinutes"`
	RPOMinutes    int  `json:"rpoMinutes"`
	TestEveryDays int  `json:"testEveryDays"`
	Zones         bool `json:"zones"`
	SecondSite    bool `json:"secondSite"`
}

var Standard = []Target{
	{Tier: 1, RTOMinutes: 60, RPOMinutes: 15, TestEveryDays: 90, Zones: true, SecondSite: true},
	{Tier: 2, RTOMinutes: 240, RPOMinutes: 60, TestEveryDays: 180, Zones: true},
	{Tier: 3, RTOMinutes: 1440, RPOMinutes: 1440, TestEveryDays: 365},
}

func target(tier int) Target { return Standard[min(max(tier, 1), 3)-1] }

type Finding struct {
	ID       string   `json:"id"`
	Priority int      `json:"priority"`
	Gap      string   `json:"gap"`
	Fix      string   `json:"fix"`
	Days     int      `json:"days"`
	Affects  []string `json:"affects"`
	Closed   bool     `json:"closed"`
	rule     string
	comp     string
}

var weight = map[int]int{1: 5, 2: 3, 3: 1}

func (e Estate) users(comp string) (names []string, tier, score int) {
	tier = 3
	for _, s := range e.Services {
		if slices.Contains(s.Needs, comp) {
			names = append(names, s.Name)
			tier = min(tier, s.Tier)
			score += weight[s.Tier]
		}
	}
	return
}

// Findings ranks gaps by the tier-weighted number of services behind them, then by effort.
func (e Estate) Findings() []Finding {
	var out []Finding
	for _, c := range e.Components {
		names, tier, score := e.users(c.ID)
		if len(names) == 0 {
			continue
		}
		t := target(tier)
		add := func(rule string, days, severity int, gap, fix string) {
			out = append(out, Finding{ID: c.ID + ":" + rule, rule: rule, comp: c.ID, Days: days,
				Priority: score * severity, Gap: gap, Fix: fix, Affects: names})
		}
		if t.SecondSite && c.Replica == "" {
			add("second-site", 8, 4, c.Name+" runs in one location only", "Add a replica in a second region with a tested failover")
		}
		if t.Zones && !c.ZoneRedundant && c.Location != "dc1" {
			add("zones", 3, 3, c.Name+" does not survive the loss of one availability zone", "Make it zone redundant")
		}
		if c.BackupMinutes > t.RPOMinutes {
			add("rpo", 2, 3, fmt.Sprintf("%s is backed up every %s; tier %d allows %s of lost data", c.Name, Dur(c.BackupMinutes), tier, Dur(t.RPOMinutes)),
				"Back up at least every "+Dur(t.RPOMinutes))
		}
		if c.Replica == "" && c.RestoreMinutes > t.RTOMinutes {
			add("rto", 5, 2, fmt.Sprintf("Restoring %s takes %s; tier %d allows %s", c.Name, Dur(c.RestoreMinutes), tier, Dur(t.RTOMinutes)),
				"Script the restore as code until it fits the target")
		}
		if c.TestedDaysAgo < 0 || c.TestedDaysAgo > t.TestEveryDays {
			when := fmt.Sprintf("was last restore tested %d days ago", c.TestedDaysAgo)
			if c.TestedDaysAgo < 0 {
				when = "has never been restore tested"
			}
			add("restore-test", 1, 2, fmt.Sprintf("%s %s; the limit is %d days", c.Name, when, t.TestEveryDays), "Run a restore test and record the time it took")
		}
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].Priority != out[j].Priority {
			return out[i].Priority > out[j].Priority
		}
		return out[i].Days < out[j].Days
	})
	return out
}

// With returns a copy of the estate as it would be once the listed findings are fixed.
func (e Estate) With(ids []string) Estate {
	found := e.Findings()
	out := e
	out.Components = slices.Clone(e.Components)
	for _, f := range found {
		if !slices.Contains(ids, f.ID) {
			continue
		}
		for i := range out.Components {
			c := &out.Components[i]
			if c.ID != f.comp {
				continue
			}
			_, tier, _ := e.users(c.ID)
			t := target(tier)
			switch f.rule {
			case "second-site":
				c.Replica = "centralus"
				if c.Location == "centralus" {
					c.Replica = "eastus2"
				}
				c.FailoverMinutes = 30
			case "zones":
				c.ZoneRedundant = true
			case "rpo":
				c.BackupMinutes = t.RPOMinutes
			case "rto":
				c.RestoreMinutes = t.RTOMinutes
			case "restore-test":
				c.TestedDaysAgo = 0
			}
		}
	}
	return out
}

type Result struct {
	Service string `json:"service"`
	Tier    int    `json:"tier"`
	Owner   string `json:"owner"`
	Down    int    `json:"downMinutes"` // -1: no way back until the location returns
	Lost    int    `json:"lostMinutes"`
	RTO     int    `json:"rtoMinutes"`
	RPO     int    `json:"rpoMinutes"`
	Meets   bool   `json:"meets"`
	Why     string `json:"why"`
}

// Drill works out what each service does when a location ("eastus2") or one zone of it ("zone:eastus2") is lost.
func (e Estate) Drill(lost string) []Result {
	loc, zone := strings.CutPrefix(lost, "zone:")
	var out []Result
	for _, s := range e.Services {
		t := target(s.Tier)
		r := Result{Service: s.Name, Tier: s.Tier, Owner: s.Owner, RTO: t.RTOMinutes, RPO: t.RPOMinutes, Why: "Not touched by this failure"}
		for _, c := range e.Components {
			if !slices.Contains(s.Needs, c.ID) || c.Location != loc || (zone && c.ZoneRedundant) {
				continue
			}
			down, data := c.RestoreMinutes, c.BackupMinutes
			how := "restore " + c.Name
			switch {
			case c.Replica != "" && c.Replica != loc:
				down, data = c.FailoverMinutes, min(c.BackupMinutes, 5)
				how = "fail over " + c.Name
			case !zone:
				// A single copy in a lost location cannot be restored in place.
				down, how = -1, "no second copy of "+c.Name
			}
			if r.Down >= 0 && (down < 0 || down > r.Down) {
				r.Down, r.Why = down, how
			}
			r.Lost = max(r.Lost, data)
		}
		r.Meets = r.Down >= 0 && r.Down <= r.RTO && r.Lost <= r.RPO
		out = append(out, r)
	}
	return out
}

func Dur(m int) string {
	switch {
	case m >= 1440 && m%1440 == 0:
		return plural(m/1440, "day")
	case m >= 60 && m%60 == 0:
		return plural(m/60, "hour")
	}
	return plural(m, "minute")
}

func plural(n int, unit string) string {
	if n == 1 {
		return "1 " + unit
	}
	return fmt.Sprintf("%d %ss", n, unit)
}
