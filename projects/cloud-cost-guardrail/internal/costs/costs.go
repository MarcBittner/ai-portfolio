// Package costs holds the synthetic spend data and every number the service states.
// Money is integer cents so totals never drift.
package costs

import (
	"fmt"
	"hash/fnv"
	"sort"
)

const (
	Today       = 18 // the synthetic month is paused on day 18 of 30
	DaysInMonth = 30
)

type Team struct {
	ID          string
	Budget      int64 // monthly, cents
	Daily       map[string]int64
	Spike       *Spike
	Description string
}

type Spike struct {
	Service  string
	FromDay  int
	ExtraDay int64
}

type Resource struct {
	ID        string
	Team      string
	Service   string
	Kind      string
	DailyCost int64
	Util      int  // percent, -1 when not applicable
	Attached  bool // volumes only
	AgeDays   int
	Owner     string // cost-center tag; empty = untagged
}

type Env struct {
	Teams     []Team
	Resources []Resource
	days      map[string][]map[string]int64 // team -> day index -> service -> cents
}

var Services = []string{"compute", "kubernetes", "gpu", "storage", "database", "network"}

func Dollars(c int64) string {
	neg := ""
	if c < 0 {
		neg, c = "-", -c
	}
	whole := fmt.Sprint(c / 100)
	var out []byte
	for i := range whole {
		if i > 0 && (len(whole)-i)%3 == 0 {
			out = append(out, ',')
		}
		out = append(out, whole[i])
	}
	return fmt.Sprintf("%s$%s", neg, out)
}

func jitter(team, svc string, day int) int64 {
	h := fnv.New32a()
	fmt.Fprintf(h, "%s/%s/%d", team, svc, day)
	return int64(h.Sum32()%1601) - 800 // -8.00% .. +8.00% in basis points
}

func Seed() *Env {
	teams := []Team{
		{ID: "platform", Budget: 4_200_000, Daily: map[string]int64{"compute": 52000, "kubernetes": 30000, "storage": 9000, "database": 16000, "network": 11000}, Description: "shared clusters and CI"},
		{ID: "payments", Budget: 3_400_000, Daily: map[string]int64{"compute": 38000, "kubernetes": 20000, "storage": 6000, "database": 24000, "network": 5000}, Description: "ledger and checkout services"},
		{ID: "search", Budget: 2_600_000, Daily: map[string]int64{"compute": 30000, "kubernetes": 18000, "storage": 14000, "database": 6000, "network": 6000}, Spike: &Spike{"network", 14, 52000}, Description: "indexing and query tier"},
		{ID: "ml-research", Budget: 5_200_000, Daily: map[string]int64{"compute": 20000, "gpu": 90000, "storage": 15000, "network": 4000}, Spike: &Spike{"gpu", 10, 110000}, Description: "training and evals"},
		{ID: "growth", Budget: 1_800_000, Daily: map[string]int64{"compute": 26000, "kubernetes": 14000, "storage": 4000, "database": 7000, "network": 4000}, Description: "experiments and campaigns"},
	}
	e := &Env{Teams: teams, days: map[string][]map[string]int64{}}
	for _, t := range teams {
		for d := 1; d <= Today; d++ {
			row := map[string]int64{}
			for svc, base := range t.Daily {
				v := base + base*jitter(t.ID, svc, d)/10000
				if t.Spike != nil && t.Spike.Service == svc && d >= t.Spike.FromDay {
					v += t.Spike.ExtraDay
				}
				row[svc] = v
			}
			e.days[t.ID] = append(e.days[t.ID], row)
		}
	}
	e.Resources = seedResources()
	return e
}

func seedResources() []Resource {
	var r []Resource
	add := func(x Resource) {
		if x.Util == 0 {
			x.Util = -1
		}
		r = append(r, x)
	}
	for _, t := range []string{"platform", "payments", "search", "ml-research", "growth"} {
		add(Resource{ID: "node-" + t + "-a", Team: t, Service: "kubernetes", Kind: "node-group", DailyCost: 9000, Util: 61, Attached: true, AgeDays: 200, Owner: "cc-" + t})
		add(Resource{ID: "db-" + t + "-main", Team: t, Service: "database", Kind: "database", DailyCost: 6000, Util: 48, Attached: true, AgeDays: 300, Owner: "cc-" + t})
		add(Resource{ID: "vol-" + t + "-data", Team: t, Service: "storage", Kind: "volume", DailyCost: 900, Util: 72, Attached: true, AgeDays: 150, Owner: "cc-" + t})
	}
	for i := 1; i <= 4; i++ {
		add(Resource{ID: fmt.Sprintf("gpu-pool-b-%d", i), Team: "ml-research", Service: "gpu", Kind: "g5.12xlarge", DailyCost: 27500, Util: 4, Attached: true, AgeDays: 9, Owner: "cc-ml-research"})
	}
	add(Resource{ID: "gpu-pool-a-1", Team: "ml-research", Service: "gpu", Kind: "g5.12xlarge", DailyCost: 27500, Util: 83, Attached: true, AgeDays: 60, Owner: "cc-ml-research"})
	add(Resource{ID: "nat-search-a", Team: "search", Service: "network", Kind: "nat-gateway", DailyCost: 58000, Util: -1, Attached: true, AgeDays: 400, Owner: "cc-search"})
	for i := 1; i <= 3; i++ {
		add(Resource{ID: fmt.Sprintf("vol-orphan-%d", i), Team: "platform", Service: "storage", Kind: "volume", DailyCost: int64(1800 + 400*i), Util: 0, Attached: false, AgeDays: 31 + 9*i, Owner: "cc-platform"})
	}
	for i := 1; i <= 5; i++ {
		add(Resource{ID: fmt.Sprintf("svc-untagged-%d", i), Team: "growth", Service: "compute", Kind: "instance", DailyCost: int64(2200 + 300*i), Util: 35, Attached: true, AgeDays: 20, Owner: ""})
	}
	return r
}

func (e *Env) Team(id string) (Team, bool) {
	for _, t := range e.Teams {
		if t.ID == id {
			return t, true
		}
	}
	return Team{}, false
}

func (e *Env) TeamIDs() []string {
	var ids []string
	for _, t := range e.Teams {
		ids = append(ids, t.ID)
	}
	return ids
}

func (e *Env) Resource(id string) (Resource, bool) {
	for _, r := range e.Resources {
		if r.ID == id {
			return r, true
		}
	}
	return Resource{}, false
}

func (e *Env) TeamResources(team string) []Resource {
	var out []Resource
	for _, r := range e.Resources {
		if r.Team == team {
			out = append(out, r)
		}
	}
	return out
}

// Series returns one service's daily cents for days 1..Today.
func (e *Env) Series(team, svc string) []int64 {
	var s []int64
	for _, row := range e.days[team] {
		s = append(s, row[svc])
	}
	return s
}

func (e *Env) Services(team string) []string {
	seen := map[string]bool{}
	for _, row := range e.days[team] {
		for k := range row {
			seen[k] = true
		}
	}
	var out []string
	for k := range seen {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}

func (e *Env) DayTotal(team string, day int) int64 {
	var n int64
	for _, v := range e.days[team][day-1] {
		n += v
	}
	return n
}

type Burn struct {
	Team      string
	Budget    int64
	MTD       int64
	Run7      int64 // mean daily spend over the last 7 days
	Forecast  int64 // MTD + Run7 * remaining days
	Committed int64 // approved changes already added to the forecast
	Status    string
}

const (
	StatusOK   = "on track"
	StatusWarn = "at risk"
	StatusOver = "projected over"
)

func (e *Env) Burn(team string, committed int64) Burn {
	t, _ := e.Team(team)
	b := Burn{Team: team, Budget: t.Budget, Committed: committed}
	for d := 1; d <= Today; d++ {
		b.MTD += e.DayTotal(team, d)
	}
	var last7 int64
	for d := Today - 6; d <= Today; d++ {
		last7 += e.DayTotal(team, d)
	}
	b.Run7 = last7 / 7
	b.Forecast = b.MTD + b.Run7*(DaysInMonth-Today) + committed
	b.Status = Classify(b.Forecast, b.Budget)
	return b
}

func Classify(forecast, budget int64) string {
	switch {
	case forecast > budget:
		return StatusOver
	case forecast*100 > budget*90:
		return StatusWarn
	}
	return StatusOK
}
