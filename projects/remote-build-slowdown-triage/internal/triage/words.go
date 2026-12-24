package triage

import (
	"fmt"
	"maps"
	"slices"
	"strings"
)

type text struct{ name, side, fix, plain string }

var texts = map[string]text{
	"queue": {"Waiting for a free executor", "platform",
		"Add executors to %s or find what else is filling it, then check its queue depth for the same hour.",
		"actions waited longer for a free executor"},
	"cachelost": {"Results missing from the remote cache", "platform",
		"Check cache eviction age and free space, and that the earlier build wrote to the same cache instance.",
		"results that should have been cached were built again"},
	"workers": {"Slower execution on workers", "platform",
		"Drain %s and compare its CPU throttling, disk and kernel with a healthy node.",
		"some of our workers ran your actions more slowly"},
	"transfer": {"Slower file transfer", "platform",
		"Look at cache read latency and the network between executors and storage in that window.",
		"inputs and outputs took longer to move"},
	"env": {"Environment variable changed", "customer",
		"Ask them to pin the action environment: --incompatible_strict_action_env and fixed --action_env values.",
		"an environment variable that is part of the cache key changed"},
	"props": {"Execution properties changed", "customer",
		"Ask why the container image or exec properties changed, and pin the image by digest.",
		"the execution properties (such as the container image) changed"},
	"flags": {"Command line changed", "customer",
		"Diff their .bazelrc and CI flags between the two runs.",
		"compiler or tool flags changed"},
	"source": {"Source or dependency edits", "customer",
		"Expected work. Worth raising only if a widely used file changed by accident.",
		"source or dependency edits caused more to be rebuilt"},
	"newwork": {"New actions", "customer",
		"Check that the new targets belong in this job.",
		"the build now has actions it did not have before"},
}

func newFactor(id string) Factor {
	t := texts[id]
	return Factor{ID: id, Name: t.name, Side: t.side, Fix: t.fix}
}

func fill(fix string, m *model, id string) string {
	seen := map[string]bool{}
	for i, s := range m.slow {
		if _, _, ok := m.affects(id, i); !ok {
			continue
		}
		if id == "queue" {
			seen["pool "+s.Pool()] = true
		} else if m.ratio[i] > 1 && s.Host != "" {
			seen[s.Host] = true
		}
	}
	names := slices.Sorted(maps.Keys(seen))
	switch {
	case len(names) == 0:
		names = []string{"the slow workers"}
	case len(names) > 3:
		names = append(names[:3], "others")
	}
	return fmt.Sprintf(fix, strings.Join(names, ", "))
}

// Span writes a duration the way a build log does.
func Span(sec float64) string {
	sign := ""
	if sec < 0 {
		sign, sec = "-", -sec
	}
	n := int(sec + 0.5)
	if n < 60 {
		return fmt.Sprintf("%s%ds", sign, n)
	}
	return fmt.Sprintf("%s%dm %02ds", sign, n/60, n%60)
}

func warnings(m *model, doubt doubts, pairs, matched int) []string {
	var w []string
	ran, queued, failed, slower := 0, 0, 0, 0
	for i, s := range m.slow {
		if s.ExitCode != 0 {
			failed++
		}
		if s.CacheHit {
			continue
		}
		ran++
		if s.HasQueue {
			queued++
		}
		if b := m.before(i); b != nil && !b.CacheHit && s.Exec > 1.3*b.Exec+1 {
			slower++
		}
	}
	if ran > 0 && queued == 0 {
		w = append(w, "The slow log records no queue time, so waiting for an executor cannot be judged. Local execution records none.")
	}
	if doubt.opaque > 0 {
		w = append(w, fmt.Sprintf("%d actions have a new cache key, but the logs do not show why. Their time is charged to no one.", doubt.opaque))
	}
	if doubt.unstable > 0 {
		w = append(w, fmt.Sprintf("%d actions gave different output from identical inputs: they are not reproducible.", doubt.unstable))
	}
	if pairs < 5 && slower > 0 {
		w = append(w, "Fewer than five unchanged actions ran in both builds, so worker speed cannot be compared.")
	}
	if failed > 0 {
		w = append(w, fmt.Sprintf("%d actions in the slow build exited with an error; a failed build may have stopped early.", failed))
	}
	if gone := len(m.base) - matched; gone > 0 {
		w = append(w, fmt.Sprintf("%d actions of the baseline are not in the slow build.", gone))
	}
	return w
}

func describeResult(r *Result) {
	slower := fmt.Sprintf("%s slower", Span(r.Delta))
	share := 0
	if t := r.Platform + r.Customer; t > 0 {
		share = int(100*r.Platform/t + 0.5)
	}
	switch r.Verdict {
	case "none":
		r.Headline = "No slowdown to explain: the second build is not meaningfully slower than the first."
	case "ours":
		r.Headline = fmt.Sprintf("This one is ours: %s, and %d%% of the time explained comes from the platform.", slower, share)
	case "theirs":
		r.Headline = fmt.Sprintf("This is their change: %s, and %d%% of the time explained comes from the customer's build.", slower, 100-share)
	case "both":
		r.Headline = fmt.Sprintf("Both: %s, %d%% from the platform and %d%% from their change.", slower, share, 100-share)
	default:
		r.Headline = fmt.Sprintf("Cannot say: %s, and the logs explain less than half of it.", slower)
	}
	r.Reply = reply(r)
}

// reply is the draft to the customer. Every figure in it comes from the result.
func reply(r *Result) string {
	if r.Verdict == "none" {
		return "We compared the two builds and the second is not meaningfully slower. If you saw a slow run, please send the execution log of that one."
	}
	var b strings.Builder
	fmt.Fprintf(&b, "We compared your two builds. The slow one took %s longer.\n", Span(r.Delta))
	section := func(side, head string) {
		first := true
		for _, f := range r.Factors {
			if f.Side != side || f.Seconds < 1 {
				continue
			}
			if first {
				fmt.Fprintf(&b, "\n%s\n", head)
				first = false
			}
			fmt.Fprintf(&b, "- about %s: %s (%d actions)\n", Span(f.Seconds), texts[f.ID].plain, f.Actions)
		}
	}
	section("platform", "On our side, which we are working on:")
	section("customer", "From changes in your build:")
	for _, f := range r.Factors {
		if f.ID == "env" && f.Seconds >= 1 {
			b.WriteString("\nWhat would help: run with --incompatible_strict_action_env and set the variables you need with --action_env, so a change to a CI machine cannot empty your cache.\n")
		}
		if f.ID == "props" && f.Seconds >= 1 {
			b.WriteString("\nWhat would help: pin the container image by digest so it only changes when you change it.\n")
		}
	}
	if r.Residual > 0.1*r.Delta {
		fmt.Fprintf(&b, "\nAbout %s we cannot explain from these logs yet.\n", Span(r.Residual))
	}
	return b.String()
}
