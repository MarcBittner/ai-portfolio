// Package ctxwin builds the model context under a token budget by compacting old tool results.
package ctxwin

import (
	"fmt"
	"strings"
)

type Item struct {
	Step    int
	Call    string
	Output  string
	Blocked bool
}

type Window struct {
	Text      string
	Tokens    int
	Budget    int
	Compacted int
}

func Tokens(s string) int { return (len(s) + 3) / 4 }

// Build keeps the newest two results verbatim and compacts older ones, oldest first, until the budget fits.
func Build(system, task string, items []Item, budget int) Window {
	lines := make([]string, len(items))
	compacted := make([]bool, len(items))
	render := func(i int) string {
		it := items[i]
		if compacted[i] {
			return fmt.Sprintf("step %d: %s -> [compacted]", it.Step, it.Call)
		}
		out := it.Output
		if it.Blocked {
			out = "[withheld by guard]"
		}
		return fmt.Sprintf("step %d: %s -> %s", it.Step, it.Call, out)
	}
	for i := range items {
		lines[i] = render(i)
	}
	head := system + "\nTASK: " + task + "\n"
	total := func() int { return Tokens(head) + Tokens(strings.Join(lines, "\n")) }
	n := 0
	for i := 0; i < len(items)-2 && total() > budget; i++ {
		compacted[i] = true
		lines[i] = render(i)
		n++
	}
	text := head + strings.Join(lines, "\n")
	return Window{Text: text, Tokens: Tokens(text), Budget: budget, Compacted: n}
}
