// Package releases knows which holes are in which release and which fixes are offered.
// Only the page server uses it. The attacker is another program and does not contain it.
package releases

import (
	"fmt"
	"slices"
	"strings"

	"consentpath/internal/gatekeep"
)

type Hole struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	What  string `json:"what"`
	Rule  string `json:"rule"` // the rule that a break of this hole shows up under
}

type Fix struct {
	ID    string `json:"id"`
	Hole  string `json:"hole"`
	Rule  string `json:"rule"`
	Label string `json:"label"`
	Diff  []Line `json:"diff"`
	mode  string
}

// Line is one line of a diff. Op is "+", "-" or " ".
type Line struct {
	Op   string `json:"op"`
	Text string `json:"text"`
}

var Holes = []Hole{
	{"swapped-consent", "Swapped consent", "The consent id is checked, but not that it belongs to this session.", "parent-yes-first"},
	{"code-used-twice", "Code used twice", "The one-time code is read, then marked as used, without a lock.", "one-code-one-use"},
	{"late-yes", "Late yes", "Consent is withdrawn while an approval is on its way. The approval writes last.", "withdrawn-is-final"},
	{"child-is-parent", "Child is parent", "The parent's page also takes the token of the child's own page.", "yes-needs-the-code"},
	{"browser-says-yes", "Browser says yes", "The age check result is taken from the browser's call.", "age-from-the-partner"},
	{"old-news", "Old news", "A signed message is accepted without a look at its time.", "deleted-stays-deleted"},
	{"wrong-customer", "Wrong customer", "One customer can use another customer's session by its id.", "one-customer"},
	{"stale-tag", "Stale tag", "After a withdrawal, a read with the old ETag still answers \"nothing changed\".", "withdrawal-is-seen"},
}

var releases = map[string]gatekeep.Flags{
	"2.6": {},
	"2.7": {"swapped-consent": gatekeep.Open, "code-used-twice": gatekeep.Open, "late-yes": gatekeep.Open, "stale-tag": gatekeep.Open},
}

// Fixes were written by hand. The run proves them or shows that they do not hold.
var Fixes = build([]Fix{
	{Hole: "swapped-consent", Label: "Check whose consent it is"},
	{Hole: "code-used-twice", Label: "Check the code twice", mode: gatekeep.CheckTwice},
	{Hole: "code-used-twice", Label: "Lock the row"},
	{Hole: "late-yes", Label: "Lock the consent first"},
	{Hole: "child-is-parent", Label: "Take only a parent's token"},
	{Hole: "browser-says-yes", Label: "Use our own record"},
	{Hole: "old-news", Label: "Check the time of the message"},
	{Hole: "wrong-customer", Label: "Compare the customer"},
	{Hole: "stale-tag", Label: "Count a withdrawal as a change"},
})

func build(fs []Fix) []Fix {
	for i := range fs {
		f := &fs[i]
		if f.mode == "" {
			f.mode = gatekeep.Closed
		}
		f.ID = f.Hole + "." + f.mode
		f.Rule = Holes[slices.IndexFunc(Holes, func(h Hole) bool { return h.ID == f.Hole })].Rule
		f.Diff = diff(branch(f.Hole, gatekeep.Open), branch(f.Hole, f.mode))
	}
	return fs
}

func Release(name string) (gatekeep.Flags, bool) {
	f, ok := releases[name]
	return clone(f), ok
}

func clone(f gatekeep.Flags) gatekeep.Flags {
	out := gatekeep.Flags{}
	for k, v := range f {
		out[k] = v
	}
	return out
}

func Planted(holes []string) (gatekeep.Flags, error) {
	f := gatekeep.Flags{}
	for _, h := range holes {
		if !slices.Contains(gatekeep.Holes, h) {
			return nil, fmt.Errorf("there is no hole %q", h)
		}
		f[h] = gatekeep.Open
	}
	return f, nil
}

// Apply gives the same release with one branch replaced.
func Apply(f gatekeep.Flags, fixID string) (gatekeep.Flags, error) {
	for _, x := range Fixes {
		if x.ID == fixID {
			out := clone(f)
			out[x.Hole] = x.mode
			return out, nil
		}
	}
	return nil, fmt.Errorf("there is no fix %q", fixID)
}

// branch cuts one branch of a hole out of the source of the service.
func branch(hole, mode string) []string {
	var out []string
	inside := false
	for line := range strings.SplitSeq(gatekeep.BranchSource, "\n") {
		text := strings.TrimSpace(line)
		switch {
		case text == "// >>> "+hole+" "+mode:
			inside = true
		case text == "// <<<":
			if inside {
				return dedent(out)
			}
		case inside:
			out = append(out, line)
		}
	}
	panic("no branch " + hole + " " + mode)
}

func dedent(lines []string) []string {
	tabs := 100
	for _, l := range lines {
		if l != "" {
			tabs = min(tabs, len(l)-len(strings.TrimLeft(l, "\t")))
		}
	}
	for i, l := range lines {
		lines[i] = strings.ReplaceAll(l[min(tabs, len(l)):], "\t", "  ")
	}
	return lines
}

func diff(a, b []string) []Line {
	common := make([][]int, len(a)+1)
	for i := range common {
		common[i] = make([]int, len(b)+1)
	}
	for i := len(a) - 1; i >= 0; i-- {
		for j := len(b) - 1; j >= 0; j-- {
			if a[i] == b[j] {
				common[i][j] = common[i+1][j+1] + 1
			} else {
				common[i][j] = max(common[i+1][j], common[i][j+1])
			}
		}
	}
	var out []Line
	i, j := 0, 0
	for i < len(a) || j < len(b) {
		switch {
		case i < len(a) && j < len(b) && a[i] == b[j]:
			out = append(out, Line{" ", a[i]})
			i, j = i+1, j+1
		case i < len(a) && (j == len(b) || common[i+1][j] >= common[i][j+1]):
			out = append(out, Line{"-", a[i]})
			i++
		default:
			out = append(out, Line{"+", b[j]})
			j++
		}
	}
	return out
}
