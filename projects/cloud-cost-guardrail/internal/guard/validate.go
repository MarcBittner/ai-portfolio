package guard

import (
	"fmt"
	"regexp"
	"strings"

	"costguard/internal/costs"
)

var (
	reID    = regexp.MustCompile(`\b(?:gpu|vol|nat|svc|node|db)-[a-z0-9]+(?:-[a-z0-9]+)*\b`)
	reMoney = regexp.MustCompile(`\$[0-9][0-9,]*`)
)

// CheckDraft accepts model text only if every resource id it names belongs to the
// finding and every dollar figure is one the code computed.
func CheckDraft(e *costs.Env, f Finding, text string) []string {
	var reasons []string
	own := map[string]bool{}
	for _, id := range f.Resources {
		own[id] = true
	}
	seen := map[string]bool{}
	cited := false
	for id := range own {
		if strings.Contains(text, id) {
			cited = true
		}
	}
	if !cited {
		reasons = append(reasons, "names none of the finding's resources")
	}
	for _, id := range reID.FindAllString(text, -1) {
		if own[id] || seen[id] {
			continue
		}
		seen[id] = true
		if r, ok := e.Resource(id); ok && r.Team != f.Team {
			reasons = append(reasons, fmt.Sprintf("names %s, which belongs to team %s", id, r.Team))
		} else if ok {
			reasons = append(reasons, fmt.Sprintf("names %s, which is not part of this finding", id))
		} else {
			reasons = append(reasons, fmt.Sprintf("names %s, which does not exist", id))
		}
	}
	allowed := map[string]bool{}
	for _, c := range []int64{f.Saving, f.AtRisk, f.Saving / 30, f.AtRisk / 30} {
		allowed[costs.Dollars(c)] = true
	}
	for _, m := range reMoney.FindAllString(f.Detail, -1) {
		allowed[strings.TrimRight(m, ",")] = true
	}
	for _, m := range reMoney.FindAllString(text, -1) {
		if !allowed[strings.TrimRight(m, ",")] {
			reasons = append(reasons, "states "+m+", which the code did not compute")
		}
	}
	return reasons
}
