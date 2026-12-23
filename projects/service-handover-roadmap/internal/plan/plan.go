// Package plan schedules the takeover of live game services, quarter by quarter.
package plan

import (
	"fmt"
	"math"
	"slices"
	"strings"
)

var Quarters = []string{"Q1 2027", "Q2 2027", "Q3 2027", "Q4 2027", "Q1 2028", "Q2 2028"}

const (
	gateEffort   = 0.25
	launchIndex  = 1
	MaxHires     = 6
	BudgetUSD    = 330000
	DefaultShare = 50
	offPeakSaves = 35000
)

var launchLoan = map[string]int{"infra": 2, "backend": 1}

type Gate struct {
	ID    string `json:"id"`
	Label string `json:"label"`
}

type Service struct {
	ID             string   `json:"id"`
	Name           string   `json:"name"`
	Discipline     string   `json:"discipline"`
	Holder         string   `json:"holder"`
	PlayersBlocked bool     `json:"playersBlocked"`
	Needs          []string `json:"needs"`
	Effort         float64  `json:"effort"`
	RunLoad        float64  `json:"runLoad"`
	MonthlyUSD     int      `json:"monthlyUsd"`
	Done           []string `json:"done"`
}

type Scenario struct {
	FeatureShare int                 `json:"featureShare"`
	MinRotation  int                 `json:"minRotation"`
	Hires        map[string]int      `json:"hires"`
	HiringSlips  bool                `json:"hiringSlips"`
	RegionLaunch bool                `json:"regionLaunch"`
	OffPeak      bool                `json:"offPeak"`
	First        string              `json:"first"`
	Passed       map[string][]string `json:"passed"`
}

func Agreed() Scenario {
	h := map[string]int{}
	for d, n := range DefaultHires {
		h[d] = n
	}
	return Scenario{FeatureShare: DefaultShare, MinRotation: 4, Hires: h}
}

type Row struct {
	Service
	Open    []string  `json:"open"`
	Work    []float64 `json:"work"`
	Owned   int       `json:"owned"` // quarter index, -1 when outside the plan
	Agreed  int       `json:"agreed"`
	Waiting string    `json:"waiting"`
}

type Capacity struct {
	Discipline string    `json:"discipline"`
	Engineers  []int     `json:"engineers"`
	Running    []float64 `json:"running"`
	Spare      []float64 `json:"spare"`
}

type Result struct {
	Quarters []string   `json:"quarters"`
	Rows     []Row      `json:"rows"`
	Capacity []Capacity `json:"capacity"`
	CostUSD  []int      `json:"costUsd"`
	Budget   int        `json:"budgetUsd"`
	Changes  []string   `json:"changes"`
	Headline string     `json:"headline"`
}

func (s Scenario) Validate() error {
	if s.FeatureShare < 0 || s.FeatureShare > 90 {
		return fmt.Errorf("featureShare must be 0 to 90")
	}
	if s.MinRotation < 2 || s.MinRotation > 8 {
		return fmt.Errorf("minRotation must be 2 to 8")
	}
	for d, n := range s.Hires {
		if !slices.Contains(Disciplines, d) || n < 0 || n > MaxHires {
			return fmt.Errorf("hires must be 0 to %d per discipline", MaxHires)
		}
	}
	if s.First != "" && find(s.First) == nil {
		return fmt.Errorf("unknown service %q", s.First)
	}
	for id, gates := range s.Passed {
		if find(id) == nil {
			return fmt.Errorf("unknown service %q", id)
		}
		for _, g := range gates {
			if !slices.ContainsFunc(Gates, func(x Gate) bool { return x.ID == g }) {
				return fmt.Errorf("unknown check %q", g)
			}
		}
	}
	return nil
}

func find(id string) *Service {
	for i := range Services {
		if Services[i].ID == id {
			return &Services[i]
		}
	}
	return nil
}

// order puts `first` and everything it needs at the head of the default order.
func order(first string) []Service {
	head := map[string]bool{}
	var mark func(string)
	mark = func(id string) {
		if s := find(id); s != nil {
			head[id] = true
			for _, n := range s.Needs {
				mark(n)
			}
		}
	}
	mark(first)
	out := slices.Clone(Services)
	slices.SortStableFunc(out, func(a, b Service) int {
		switch {
		case head[a.ID] == head[b.ID]:
			return 0
		case head[a.ID]:
			return -1
		}
		return 1
	})
	return out
}

func engineers(s Scenario, d string, q int) int {
	arrivals := q
	if s.HiringSlips && arrivals > 0 {
		arrivals--
	}
	n := startTeam[d] + s.Hires[d]*arrivals
	if s.RegionLaunch && q == launchIndex {
		n -= launchLoan[d]
	}
	return max(n, 0)
}

func round(f float64) float64 { return math.Round(f*100) / 100 }

func schedule(s Scenario) ([]Row, []Capacity, []int) {
	rows := []Row{}
	left := map[string]float64{}
	for _, svc := range order(s.First) {
		open := []string{}
		for _, g := range Gates {
			if !slices.Contains(svc.Done, g.ID) && !slices.Contains(s.Passed[svc.ID], g.ID) {
				open = append(open, g.ID)
			}
		}
		if svc.Needs == nil {
			svc.Needs = []string{}
		}
		if s.OffPeak && svc.ID == "fleet" {
			svc.MonthlyUSD -= offPeakSaves
		}
		left[svc.ID] = svc.Effort + gateEffort*float64(len(open))
		rows = append(rows, Row{Service: svc, Open: open, Work: make([]float64, len(Quarters)), Owned: -1})
	}
	owned := map[string]bool{}
	caps := []Capacity{}
	for _, d := range Disciplines {
		caps = append(caps, Capacity{Discipline: d})
	}
	cost := []int{}
	for q := range Quarters {
		free := map[string]float64{}
		for i, d := range Disciplines {
			n := engineers(s, d, q)
			run := 0.0
			for _, r := range rows {
				if r.Discipline == d && owned[r.ID] {
					run += r.RunLoad
				}
			}
			free[d] = math.Max(0, float64(n)*float64(100-s.FeatureShare)/100-run)
			caps[i].Engineers = append(caps[i].Engineers, n)
			caps[i].Running = append(caps[i].Running, round(run))
		}
		for i := range rows {
			r := &rows[i]
			if owned[r.ID] {
				continue
			}
			missing := []string{}
			for _, n := range r.Needs {
				if !owned[n] {
					missing = append(missing, find(n).Name)
				}
			}
			n := engineers(s, r.Discipline, q)
			switch {
			case len(missing) > 0:
				r.Waiting = "Needs " + strings.Join(missing, " and ") + " first"
			case r.PlayersBlocked && n < s.MinRotation:
				r.Waiting = fmt.Sprintf("%s has %d engineers; on-call needs %d", r.Discipline, n, s.MinRotation)
			case free[r.Discipline] <= 0:
				r.Waiting = "No spare " + r.Discipline + " engineer"
			default:
				w := math.Min(free[r.Discipline], left[r.ID])
				free[r.Discipline] -= w
				left[r.ID] -= w
				r.Work[q] = round(w)
				if left[r.ID] < 0.001 {
					owned[r.ID] = true
					r.Owned = q
					r.Waiting = ""
				} else {
					r.Waiting = "Not enough spare " + r.Discipline + " time"
				}
			}
		}
		total := 0
		for _, r := range rows {
			if owned[r.ID] {
				total += r.MonthlyUSD
			}
		}
		cost = append(cost, total)
		for i, d := range Disciplines {
			caps[i].Spare = append(caps[i].Spare, round(free[d]))
		}
	}
	return rows, caps, cost
}

func label(q int) string {
	if q < 0 {
		return "after " + Quarters[len(Quarters)-1]
	}
	return Quarters[q]
}

func rank(q int) int {
	if q < 0 {
		return len(Quarters)
	}
	return q
}

// Build schedules s and lists every takeover date that differs from the agreed plan.
func Build(s Scenario) Result {
	base, _, _ := schedule(Agreed())
	agreed := map[string]int{}
	for _, r := range base {
		agreed[r.ID] = r.Owned
	}
	rows, caps, cost := schedule(s)
	changes := []string{}
	done, over := 0, -1
	for i := range rows {
		r := &rows[i]
		r.Agreed = agreed[r.ID]
		if r.Owned >= 0 {
			done++
		}
		if d := rank(r.Owned) - rank(r.Agreed); d != 0 {
			word := "later"
			if d < 0 {
				word = "earlier"
			}
			changes = append(changes, fmt.Sprintf("%s moves %s: %s, was %s.", r.Name, word, label(r.Owned), label(r.Agreed)))
		}
	}
	for q, c := range cost {
		if c > BudgetUSD {
			over = q
			break
		}
	}
	head := fmt.Sprintf("The studio owns %d of %d services by %s.", done, len(rows), Quarters[len(Quarters)-1])
	for _, r := range rows {
		if r.ID == "matchmaking" {
			head += " Matchmaking: " + label(r.Owned) + "."
		}
	}
	if over >= 0 {
		head += " Live cost passes the budget in " + Quarters[over] + "."
	}
	return Result{Quarters: Quarters, Rows: rows, Capacity: caps, CostUSD: cost, Budget: BudgetUSD, Changes: changes, Headline: head}
}
