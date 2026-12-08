package guard

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"

	"costguard/internal/costs"
)

// Hourly prices in hundredths of a cent, so integer maths stays exact.
var Catalog = map[string]int64{
	"t3.medium": 416, "m6i.xlarge": 1920, "c6i.2xlarge": 3400, "r6i.2xlarge": 5040,
	"g5.2xlarge": 12120, "g5.12xlarge": 56720, "p4d.24xlarge": 327700,
}

const (
	Allow = "allow"
	Need  = "needs approval"
	Deny  = "deny"

	approvalCeiling = 500_000 // cents: a single request above $5,000 always needs a human
)

type Request struct {
	Team     string
	Instance string
	Count    int
	Days     int
}

type Verdict struct {
	Decision string
	Reasons  []string
	Cost     int64 // charged to this month's forecast
	Before   int64
	After    int64
	Budget   int64
}

func isGPU(inst string) bool {
	return strings.HasPrefix(inst, "g5.") || strings.HasPrefix(inst, "p4d.")
}

func (r Request) String() string {
	return fmt.Sprintf("%d x %s for %d days, team %s", r.Count, r.Instance, r.Days, r.Team)
}

func (r Request) MonthCost() int64 {
	days := r.Days
	if rem := costs.DaysInMonth - costs.Today; days > rem {
		days = rem
	}
	return int64(r.Count) * 24 * int64(days) * Catalog[r.Instance] / 100
}

// Evaluate is the policy. The model never reaches this function's inputs unvalidated.
func Evaluate(e *costs.Env, forecast int64, r Request) Verdict {
	t, ok := e.Team(r.Team)
	v := Verdict{Before: forecast}
	if !ok {
		v.Decision, v.Reasons = Deny, []string{"unknown team " + strconv.Quote(r.Team)}
		return v
	}
	v.Budget = t.Budget
	if _, ok := Catalog[r.Instance]; !ok {
		v.Decision, v.Reasons = Deny, []string{r.Instance + " is not in the price catalog, so it cannot be costed"}
		return v
	}
	if r.Count < 1 || r.Count > 64 || r.Days < 1 || r.Days > 90 {
		v.Decision, v.Reasons = Deny, []string{"count must be 1-64 and days 1-90"}
		return v
	}
	if isGPU(r.Instance) && r.Team != "ml-research" {
		v.Decision, v.Reasons = Deny, []string{"GPU instance families are reserved for ml-research"}
		return v
	}
	v.Cost = r.MonthCost()
	v.After = forecast + v.Cost
	switch {
	case v.After > t.Budget:
		v.Decision = Deny
		v.Reasons = []string{fmt.Sprintf("forecast would be %s against a %s budget, %s over", costs.Dollars(v.After), costs.Dollars(t.Budget), costs.Dollars(v.After-t.Budget))}
	case v.After*100 > t.Budget*90:
		v.Decision = Need
		v.Reasons = []string{fmt.Sprintf("forecast would reach %s of the budget (limit for self-service is 90%%)", pct(v.After, t.Budget))}
	case v.Cost > approvalCeiling:
		v.Decision = Need
		v.Reasons = []string{fmt.Sprintf("%s this month is above the %s single-request ceiling", costs.Dollars(v.Cost), costs.Dollars(approvalCeiling))}
	default:
		v.Decision = Allow
		v.Reasons = []string{fmt.Sprintf("forecast stays at %s of the budget", pct(v.After, t.Budget))}
	}
	return v
}

func pct(a, b int64) string { return fmt.Sprintf("%d%%", a*100/b) }

var (
	reCount = regexp.MustCompile(`(?i)\b(\d+)\s*(?:x\s*)?(?:new\s+)?(?:[a-z]+\s+)?([a-z]\d[a-z]*\.[a-z0-9]+)`)
	reDays  = regexp.MustCompile(`(?i)\b(\d+)\s*(day|week)s?\b`)
	reTeam  = regexp.MustCompile(`(?i)\b(platform|payments|search|ml-research|growth)\b`)
)

// ParseText is the deterministic parser: it handles the common phrasings and refuses the rest.
func ParseText(text, defaultTeam string) (Request, error) {
	var r Request
	if m := reTeam.FindStringSubmatch(text); m != nil {
		r.Team = strings.ToLower(m[1])
	} else if defaultTeam != "" {
		r.Team = defaultTeam
	} else {
		return r, fmt.Errorf("no team named")
	}
	m := reCount.FindStringSubmatch(text)
	if m == nil {
		return r, fmt.Errorf("no count and instance type found")
	}
	r.Count, _ = strconv.Atoi(m[1])
	r.Instance = strings.ToLower(m[2])
	d := reDays.FindStringSubmatch(text)
	if d == nil {
		return r, fmt.Errorf("no duration found")
	}
	r.Days, _ = strconv.Atoi(d[1])
	if strings.EqualFold(d[2], "week") {
		r.Days *= 7
	}
	return r, nil
}
