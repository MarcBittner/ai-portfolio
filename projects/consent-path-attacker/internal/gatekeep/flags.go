package gatekeep

import (
	"bufio"
	"fmt"
	"io"
	"slices"
	"strings"
)

const (
	Closed     = "closed"
	Open       = "open"
	CheckTwice = "check-twice"
)

var Holes = []string{
	"swapped-consent", "code-used-twice", "late-yes", "child-is-parent",
	"browser-says-yes", "old-news", "wrong-customer", "stale-tag",
}

// Flags maps a hole to the branch this release was built with. A missing hole is closed.
type Flags map[string]string

func (f Flags) mode(hole string) string {
	if m, ok := f[hole]; ok {
		return m
	}
	return Closed
}

// ReadFlags reads one hole per line, with an optional branch name after it.
func ReadFlags(r io.Reader) (Flags, error) {
	f := Flags{}
	sc := bufio.NewScanner(r)
	for n := 1; sc.Scan(); n++ {
		line, _, _ := strings.Cut(sc.Text(), "#")
		words := strings.Fields(line)
		if len(words) == 0 {
			continue
		}
		mode := Open
		if len(words) == 2 {
			mode = words[1]
		}
		known := mode == Open || mode == Closed || (mode == CheckTwice && words[0] == "code-used-twice")
		if len(words) > 2 || !slices.Contains(Holes, words[0]) || !known {
			return nil, fmt.Errorf("flag file line %d: %q is not a hole and a branch", n, sc.Text())
		}
		f[words[0]] = mode
	}
	return f, sc.Err()
}

func (f Flags) String() string {
	var b strings.Builder
	for _, h := range Holes {
		if m := f.mode(h); m != Closed {
			fmt.Fprintf(&b, "%s %s\n", h, m)
		}
	}
	return b.String()
}
