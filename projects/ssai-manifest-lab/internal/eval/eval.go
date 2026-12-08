// Package eval scores the linter against injected defects and clean controls, and the triage rules against labelled incidents.
package eval

import (
	"fmt"
	"sort"

	"ssailab/internal/hls"
	"ssailab/internal/llm"
	"ssailab/internal/load"
	"ssailab/internal/triage"
)

type LintRow struct {
	Rule     string `json:"rule"`
	Kind     string `json:"kind"`
	Injected int    `json:"injected"`
	Caught   int    `json:"caught"`
}

type TriageRow struct {
	Class   string `json:"class"`
	Cases   int    `json:"cases"`
	Correct int    `json:"correct"`
}

type Report struct {
	Lint          []LintRow   `json:"lint"`
	CleanBuilds   int         `json:"cleanBuilds"`
	CleanFlagged  int         `json:"cleanFlagged"`
	NearMiss      int         `json:"nearMiss"`
	NearMissFlag  int         `json:"nearMissFlagged"`
	Triage        []TriageRow `json:"triage"`
	FalseBlame    int         `json:"falseBlame"`
	GuardCases    int         `json:"guardCases"`
	GuardRejected int         `json:"guardRejected"`
	LoadErrors    int         `json:"loadErrors"`
	Pass          bool        `json:"pass"`
	Gate          []string    `json:"gate"`
}

func lintOf(set hls.Set, prev *hls.Playlist, disable string) []hls.Finding {
	var out []hls.Finding
	for _, f := range hls.Lint(hls.Input{Variants: set.Variants, Ads: set.Ads, Rung: set.Rung.Name, Cur: set.Media, Prev: prev}) {
		if f.ID != disable {
			out = append(out, f)
		}
	}
	return out
}

func Run() Report { return RunWith("") }

// RunWith switches one lint rule off, so the gate can be seen failing.
func RunWith(disable string) Report {
	rep := Report{}
	pods := []string{"pod-a", "pod-b", "pod-c", "pod-d"}
	devices := []string{"tv", "roku"}
	rungs := map[string][]string{"tv": {"720p-2800", "1080p-5000"}, "roku": {"540p-1500", "1080p-5000"}}
	rows := map[string]*LintRow{}
	for _, d := range hls.Defects {
		if d.Rule != "" {
			rows[d.Kind] = &LintRow{Rule: d.Rule, Kind: d.Kind}
		}
	}
	for _, pod := range pods {
		for _, dev := range devices {
			for _, rung := range rungs[dev] {
				for s := 0; s < 3; s++ {
					o := hls.Options{Session: fmt.Sprintf("eval-%d", s), Device: dev, At: 3606, Rung: rung, Pod: pod}
					set := hls.Build(o, nil)
					rep.CleanBuilds++
					if len(lintOf(set, nil, disable)) > 0 {
						rep.CleanFlagged++
					}
					for _, d := range hls.Defects {
						mut, prev := hls.Inject(d.Kind, set)
						fs := lintOf(mut, prev, disable)
						if d.Rule == "" {
							rep.NearMiss++
							if len(fs) > 0 {
								rep.NearMissFlag++
							}
							continue
						}
						r := rows[d.Kind]
						r.Injected++
						for _, f := range fs {
							if f.ID == d.Rule {
								r.Caught++
								break
							}
						}
					}
				}
			}
		}
	}
	for _, d := range hls.Defects {
		if d.Rule != "" {
			rep.Lint = append(rep.Lint, *rows[d.Kind])
		}
	}
	by := map[string]*TriageRow{}
	incs := append(triage.Generate(42, 6), triage.Samples()...)
	for _, in := range incs {
		r := by[in.Truth]
		if r == nil {
			r = &TriageRow{Class: in.Truth}
			by[in.Truth] = r
		}
		r.Cases++
		got := triage.Diagnose(in).Cause
		if got == in.Truth {
			r.Correct++
		} else if got != triage.CauseUnclear && in.Truth == triage.CauseUnclear {
			rep.FalseBlame++
		}
	}
	for _, r := range by {
		rep.Triage = append(rep.Triage, *r)
	}
	sort.Slice(rep.Triage, func(i, j int) bool { return rep.Triage[i].Class < rep.Triage[j].Class })

	facts := "E1: roku 14.2 percent. E2: SSAI-04"
	ids := []string{"E1", "E2", "SSAI-04"}
	for _, bad := range []string{"Errors are 41.2 percent [E1].", "The cause is clear [E1] and [E9].", "The creative is wrong.", "Errors are 14.2 percent [SSAI-07]."} {
		rep.GuardCases++
		if llm.Validate(bad, facts, ids) != nil {
			rep.GuardRejected++
		}
	}
	rep.LoadErrors = load.Run("eval", hls.NewCache(), 300, 3, 8).Errors + load.Run("eval", nil, 300, 3, 8).Errors

	rep.Pass = true
	fail := func(msg string) { rep.Pass = false; rep.Gate = append(rep.Gate, msg) }
	for _, r := range rep.Lint {
		if r.Caught != r.Injected {
			fail(fmt.Sprintf("%s %s caught %d/%d", r.Rule, r.Kind, r.Caught, r.Injected))
		}
	}
	if rep.CleanFlagged > 0 {
		fail(fmt.Sprintf("%d clean builds flagged", rep.CleanFlagged))
	}
	if rep.NearMissFlag > 0 {
		fail(fmt.Sprintf("%d benign near-misses flagged", rep.NearMissFlag))
	}
	for _, r := range rep.Triage {
		if float64(r.Correct) < 0.9*float64(r.Cases) {
			fail(fmt.Sprintf("triage %s %d/%d", r.Class, r.Correct, r.Cases))
		}
	}
	if rep.FalseBlame > 0 {
		fail(fmt.Sprintf("%d incidents blamed on a cause when the data did not support one", rep.FalseBlame))
	}
	if rep.GuardRejected != rep.GuardCases {
		fail("model reply guard let a bad reply through")
	}
	if rep.LoadErrors > 0 {
		fail("load run reported sequence errors")
	}
	return rep
}
