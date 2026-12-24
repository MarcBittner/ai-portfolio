package triage

import (
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"maps"
	"regexp"
	"slices"
	"strings"

	"remote-build-slowdown-triage/internal/execlog"
)

var (
	configDir = regexp.MustCompile(`bazel-out/[^/]+/`)
	secretish = regexp.MustCompile(`(?i)token|secret|passw|credential|api[-_]?key|auth|private|cookie|bearer|_key\b`)
)

func norm(p string) string { return configDir.ReplaceAllString(p, "bazel-out/*/") }

// shown is a value as it may appear on screen: secrets masked, long strings cut.
func shown(name, v string) string {
	if secretish.MatchString(name) || secretish.MatchString(v) {
		return "(hidden)"
	}
	if len(v) > 90 {
		return v[:60] + "…" + v[len(v)-25:]
	}
	return v
}

func key(s *execlog.Spawn) string {
	out := ""
	switch {
	case len(s.Listed) > 0:
		out = s.Listed[0]
	case len(s.Outputs) > 0:
		out = slices.Min(slices.Collect(maps.Keys(s.Outputs)))
	default:
		h := sha256.Sum256([]byte(strings.Join(s.Args, "\x00")))
		out = hex.EncodeToString(h[:8])
	}
	return s.Label + "|" + s.Mnemonic + "|" + norm(out)
}

func keys(spawns []*execlog.Spawn) []string {
	seen := map[string]int{}
	out := make([]string, len(spawns))
	for i, s := range spawns {
		k := key(s)
		seen[k]++
		if n := seen[k]; n > 1 {
			k = fmt.Sprintf("%s#%d", k, n)
		}
		out[i] = k
	}
	return out
}

func byNorm(m map[string]string) map[string]string {
	r := make(map[string]string, len(m))
	for p, h := range m {
		r[norm(p)] = h
	}
	return r
}

func mapDiff(before, after map[string]string) []string {
	var names []string
	for k, v := range after {
		if w, ok := before[k]; !ok || w != v {
			names = append(names, k)
		}
	}
	for k := range before {
		if _, ok := after[k]; !ok {
			names = append(names, k)
		}
	}
	slices.Sort(names)
	return names
}

func describe(before, after map[string]string, names []string) string {
	var parts []string
	for _, n := range names[:min(len(names), 2)] {
		old, had := before[n]
		now, has := after[n]
		switch {
		case !had:
			parts = append(parts, fmt.Sprintf("%s added: %s", n, shown(n, now)))
		case !has:
			parts = append(parts, fmt.Sprintf("%s removed (was %s)", n, shown(n, old)))
		default:
			parts = append(parts, fmt.Sprintf("%s: %s → %s", n, shown(n, old), shown(n, now)))
		}
	}
	if len(names) > 2 {
		parts = append(parts, fmt.Sprintf("and %d more", len(names)-2))
	}
	return strings.Join(parts, "; ")
}

func argDiff(before, after []string) string {
	a, b := map[string]int{}, map[string]int{}
	for _, x := range before {
		a[norm(x)]++
	}
	var added []string
	for _, x := range after {
		n := norm(x)
		b[n]++
		if b[n] > a[n] {
			added = append(added, n)
		}
	}
	var gone []string
	seen := map[string]int{}
	for _, x := range before {
		n := norm(x)
		seen[n]++
		if seen[n] > b[n] {
			gone = append(gone, n)
		}
	}
	part := func(word string, xs []string) string {
		if len(xs) == 0 {
			return ""
		}
		var s []string
		for _, x := range xs[:min(len(xs), 3)] {
			s = append(s, shown(x, x))
		}
		return word + " " + strings.Join(s, " ") + " "
	}
	if len(added)+len(gone) == 0 {
		return "same words, different order"
	}
	return strings.TrimSpace(part("added", added) + part("removed", gone))
}

type cause struct {
	id, detail string
	root       string // the reason at the start of the chain
}

func direct(id, detail string) cause { return cause{id, detail, detail} }

// Earlier wins when an action inherits from several inputs.
var priority = []string{"cachelost", "env", "props", "flags", "source", "newwork"}

// classify says why each action that ran in the slow build had to run. order is topological,
// so an action whose inputs changed can take over the reason of the action that made them.
func classify(base, slow []*execlog.Spawn, match, order []int, producer map[string]int) ([]cause, int) {
	out := make([]cause, len(slow))
	unstable := 0
	for _, i := range order {
		s := slow[i]
		if match[i] < 0 {
			out[i] = direct("newwork", "not in the baseline build")
			continue
		}
		b := base[match[i]]
		if s.CacheHit {
			continue
		}
		changed := mapDiff(byNorm(b.Inputs), byNorm(s.Inputs))
		env := mapDiff(b.Env, s.Env)
		props := mapDiff(b.Props, s.Props)
		sameArgs := slices.EqualFunc(b.Args, s.Args, func(x, y string) bool { return norm(x) == norm(y) })
		sameKey := s.Digest != "" && s.Digest == b.Digest
		switch {
		case sameKey || (len(env)+len(props)+len(changed) == 0 && sameArgs && (s.Digest == "" || b.Digest == "")):
			if !s.Cacheable || b.ExitCode != 0 {
				continue
			}
			detail := "same inputs, command and environment as the baseline, yet it ran again"
			if len(b.Outputs) > 0 && len(mapDiff(byNorm(b.Outputs), byNorm(s.Outputs))) > 0 {
				unstable++
				detail += "; its output differs, so the action is not reproducible"
			}
			out[i] = direct("cachelost", detail)
		case len(env) > 0:
			out[i] = direct("env", describe(b.Env, s.Env, env))
		case len(props) > 0:
			out[i] = direct("props", describe(b.Props, s.Props, props))
		case !sameArgs:
			out[i] = direct("flags", argDiff(b.Args, s.Args))
		case len(changed) > 0:
			out[i] = fromInputs(s, i, changed, out, producer)
		default:
			out[i] = direct("flags", "the cache key differs but the log shows no difference")
		}
	}
	return out, unstable
}

func fromInputs(s *execlog.Spawn, self int, changed []string, causes []cause, producer map[string]int) cause {
	raw := make(map[string]string, len(s.Inputs))
	for p := range s.Inputs {
		raw[norm(p)] = p
	}
	var edited []string
	var up cause
	from := ""
	for _, p := range changed {
		j, made := producer[raw[p]]
		if !made || j == self || causes[j].id == "" {
			edited = append(edited, p)
			continue
		}
		if up.id == "" || slices.Index(priority, causes[j].id) < slices.Index(priority, up.id) {
			up, from = causes[j], p
		}
	}
	// A changed file that no rebuilt action produced is an edit in its own right.
	if len(edited) > 0 {
		more := ""
		if len(edited) > 1 {
			more = fmt.Sprintf(" and %d more", len(edited)-1)
		}
		return direct("source", "input changed: "+edited[0]+more)
	}
	return cause{up.id, "follows from " + from + ": " + up.root, up.root}
}
