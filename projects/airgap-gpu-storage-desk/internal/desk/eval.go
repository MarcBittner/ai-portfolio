package desk

import (
	"errors"
	"fmt"
	"strings"
)

type Case struct {
	Name string
	OK   bool
	Note string
}

func layers(v View) string {
	s := []string{}
	for _, f := range v.Finds {
		s = append(s, f.Volume+":"+f.Layer)
	}
	return strings.Join(s, " ")
}

// Eval drives the whole guided path and checks each step's outcome.
func Eval() []Case {
	d := New()
	const c = "gpu-train"
	out := []Case{}
	check := func(name string, ok bool, note string) { out = append(out, Case{name, ok, note}) }
	view := func() View { return d.State().Clusters[0] }

	_, err := d.Sync(c)
	check("sync refused before preflight passes", errors.Is(err, ErrBlocked), fmt.Sprint(err))
	for _, k := range view().Checks {
		if !k.OK {
			_ = d.Fix(c, k.ID)
		}
	}
	acts, err := d.Sync(c)
	check("three claims provisioned", err == nil && len(acts) == 12 && len(view().Volumes) == 3, fmt.Sprint(len(acts), " calls"))

	// Each pass applies every proposed edit, then syncs.
	for i, want := range []string{"train-shards:client llm-checkpoints:network", "train-shards:storage llm-checkpoints:storage", ""} {
		v := view()
		check(fmt.Sprintf("diagnosis %d", i+1), layers(v) == want, layers(v))
		done := map[Edit]bool{}
		for _, f := range v.Finds {
			if f.Edit != nil && !done[*f.Edit] {
				done[*f.Edit] = true
				_ = d.Commit(c, *f.Edit)
			}
		}
		_, _ = d.Sync(c)
	}

	_ = d.DropExport(c, "train-shards")
	broken := layers(view())
	acts, _ = d.Sync(c)
	check("deleted export found and restored", broken == "train-shards:storage" && len(acts) == 1 && layers(view()) == "", broken)
	check("shrink refused", d.Commit(c, Edit{Claim: "llm-checkpoints", SizeGiB: 1}) != nil, "")
	return out
}
