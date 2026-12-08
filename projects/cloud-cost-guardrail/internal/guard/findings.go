package guard

import (
	"fmt"
	"sort"
	"strings"

	"costguard/internal/costs"
)

const MaxBlast = 3 // resources one change set may touch

const (
	Open     = "open"
	Approved = "approved"
	Applied  = "applied"
	Split    = "split"
)

type Finding struct {
	ID        string
	Kind      string // idle, orphan, untagged, spike
	Team      string
	Title     string
	Resources []string
	Saving    int64 // monthly run-rate cents
	AtRisk    int64 // untagged spend that cannot be charged back
	Status    string
	Parent    string
	Detail    string
}

func (f Finding) Facts() string {
	var b strings.Builder
	fmt.Fprintf(&b, "team=%s kind=%s resources=%s", f.Team, f.Kind, strings.Join(f.Resources, ","))
	if f.Saving > 0 {
		fmt.Fprintf(&b, " monthly_saving=%s", costs.Dollars(f.Saving))
	}
	if f.AtRisk > 0 {
		fmt.Fprintf(&b, " monthly_unallocated=%s", costs.Dollars(f.AtRisk))
	}
	fmt.Fprintf(&b, " detail=%s", f.Detail)
	return b.String()
}

func ids(rs []costs.Resource) []string {
	var out []string
	for _, r := range rs {
		out = append(out, r.ID)
	}
	sort.Strings(out)
	return out
}

func sum(rs []costs.Resource) int64 {
	var n int64
	for _, r := range rs {
		n += r.DailyCost
	}
	return n
}

func plural(n int, w string) string {
	if n == 1 {
		return fmt.Sprintf("%d %s", n, w)
	}
	return fmt.Sprintf("%d %ss", n, w)
}

// Detect runs the four rules over the environment. Every number comes from the seed data.
func Detect(e *costs.Env) []Finding {
	var out []Finding
	idleBy := map[string]int64{}
	for _, t := range e.TeamIDs() {
		rs := e.TeamResources(t)
		var idle, orphan, untagged []costs.Resource
		for _, r := range rs {
			switch {
			case r.Owner == "":
				untagged = append(untagged, r)
			case !r.Attached && r.AgeDays >= 30:
				orphan = append(orphan, r)
			case r.Util >= 0 && r.Util < 10 && r.DailyCost >= 10000:
				idle = append(idle, r)
			}
		}
		if len(idle) > 0 {
			idleBy[t+"/"+idle[0].Service] = sum(idle)
			out = append(out, Finding{ID: "idle-" + t, Kind: "idle", Team: t, Resources: ids(idle), Saving: sum(idle) * 30, Status: Open,
				Title:  fmt.Sprintf("%s idle %s nodes", plural(len(idle), "node"), idle[0].Service),
				Detail: fmt.Sprintf("utilisation %d%% on %s, costing %s a day together", idle[0].Util, idle[0].Kind, costs.Dollars(sum(idle)))})
		}
		if len(orphan) > 0 {
			out = append(out, Finding{ID: "orphan-" + t, Kind: "orphan", Team: t, Resources: ids(orphan), Saving: sum(orphan) * 30, Status: Open,
				Title:  plural(len(orphan), "unattached volume") + " older than 30 days",
				Detail: fmt.Sprintf("no instance attached, oldest %d days, %s a day together", orphan[len(orphan)-1].AgeDays, costs.Dollars(sum(orphan)))})
		}
		if len(untagged) > 0 {
			out = append(out, Finding{ID: "untagged-" + t, Kind: "untagged", Team: t, Resources: ids(untagged), AtRisk: sum(untagged) * 30, Status: Open,
				Title:  plural(len(untagged), "resource") + " with no cost-center tag",
				Detail: fmt.Sprintf("%s a day cannot be charged back to a budget", costs.Dollars(sum(untagged)))})
		}
	}
	for _, t := range e.TeamIDs() {
		for _, svc := range e.Services(t) {
			s := e.Series(t, svc)
			n := len(s)
			var base, recent int64
			for _, v := range s[:n-4] {
				base += v
			}
			base /= int64(n - 4)
			for _, v := range s[n-3:] {
				recent += v
			}
			recent /= 3
			delta := recent - base
			if recent*100 < base*150 || delta < 5000 {
				continue
			}
			if idle, ok := idleBy[t+"/"+svc]; ok && idle*100 >= delta*80 {
				continue
			}
			var rs []costs.Resource
			for _, r := range e.TeamResources(t) {
				if r.Service == svc {
					rs = append(rs, r)
				}
			}
			sort.Slice(rs, func(i, j int) bool { return rs[i].DailyCost > rs[j].DailyCost })
			if len(rs) > 1 {
				rs = rs[:1]
			}
			out = append(out, Finding{ID: "spike-" + t + "-" + svc, Kind: "spike", Team: t, Resources: ids(rs), Saving: delta * 30, Status: Open,
				Title:  fmt.Sprintf("%s spend jumped %s a day", svc, costs.Dollars(delta)),
				Detail: fmt.Sprintf("%s a day over the last 3 days against %s a day before", costs.Dollars(recent), costs.Dollars(base))})
		}
	}
	return out
}

func SplitInto(f Finding) []Finding {
	var out []Finding
	for i := 0; i*MaxBlast < len(f.Resources); i++ {
		lo, hi := i*MaxBlast, (i+1)*MaxBlast
		if hi > len(f.Resources) {
			hi = len(f.Resources)
		}
		c := f
		c.ID = fmt.Sprintf("%s.%d", f.ID, i+1)
		c.Parent = f.ID
		c.Resources = f.Resources[lo:hi]
		c.Status = Open
		share := int64(len(c.Resources)) * 1000 / int64(len(f.Resources))
		c.Saving = f.Saving * share / 1000
		c.AtRisk = f.AtRisk * share / 1000
		c.Title = fmt.Sprintf("%s (part %d)", f.Title, i+1)
		out = append(out, c)
	}
	return out
}
