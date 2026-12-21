package advisor

import (
	"fmt"
	"sort"
	"strings"
)

func (d Decision) Markdown() string {
	sc, _ := FindScenario(d.ScenarioID)
	var chosen Ranked
	for _, r := range d.Analysis.Ranking {
		if r.Option.ID == d.Chosen {
			chosen = r
		}
	}
	var b strings.Builder
	fmt.Fprintf(&b, "# %s: %s\n\nStatus: **%s**  \nAuthor: %s\n\n## Context\n\n%s\n\n## Decision\n\n%s. %s\n\n", d.ID, d.Title, d.Status, d.Author, sc.Question, chosen.Option.Name, chosen.Option.Detail)
	if d.Override != "" {
		fmt.Fprintf(&b, "Ranked #%d by the weighted score; chosen anyway because: %s\n\n", chosen.Rank, d.Override)
	}
	b.WriteString("## Options considered\n\n| # | Option | Score | Standards drift |\n|---|---|---|---|\n")
	for _, r := range d.Analysis.Ranking {
		dr := "none"
		if len(r.Drift) > 0 {
			var f []string
			for _, x := range r.Drift {
				f = append(f, x.Field+" ("+x.Severity+")")
			}
			dr = strings.Join(f, ", ")
		}
		fmt.Fprintf(&b, "| %d | %s | %.1f | %s |\n", r.Rank, r.Option.Name, r.Score, dr)
	}
	b.WriteString("\n## Weights\n\n")
	for _, c := range Criteria {
		fmt.Fprintf(&b, "- %s: %d\n", c.Name, d.Weights[c.ID])
	}
	if len(d.Analysis.Flips) > 0 {
		b.WriteString("\n## What would change the answer\n\n")
		for _, f := range d.Analysis.Flips {
			fmt.Fprintf(&b, "- %s weighted %d makes **%s** the winner\n", critName(f.Criterion), f.Weight, f.Winner)
		}
	}
	if len(d.Exceptions) > 0 {
		b.WriteString("\n## Recorded exceptions to platform standards\n\n")
		keys := make([]string, 0, len(d.Exceptions))
		for k := range d.Exceptions {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		for _, k := range keys {
			fmt.Fprintf(&b, "- %s: %s\n", k, d.Exceptions[k])
		}
	}
	tests, rollout := PlanFor(chosen.Option)
	b.WriteString("\n## Verification\n\n")
	for _, t := range tests {
		fmt.Fprintf(&b, "- %s\n", t)
	}
	b.WriteString("\n## Rollout\n\n")
	for i, t := range rollout {
		fmt.Fprintf(&b, "%d. %s\n", i+1, t)
	}
	if len(d.Reviews) > 0 {
		b.WriteString("\n## Review log\n\n")
		for _, r := range d.Reviews {
			fmt.Fprintf(&b, "- %s (%s): %s. %s\n", r.Reviewer, r.Role, r.Verdict, r.Comment)
		}
	}
	return b.String()
}

func critName(id string) string {
	for _, c := range Criteria {
		if c.ID == id {
			return c.Name
		}
	}
	return id
}
