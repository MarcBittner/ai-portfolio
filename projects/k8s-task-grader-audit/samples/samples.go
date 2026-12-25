// Package samples holds the invented tasks the page opens with.
package samples

import (
	"embed"
	"strings"

	"graderaudit/internal/audit"
)

//go:embed */*.yaml */task.md
var files embed.FS

// All returns the sample tasks in order.
func All() []audit.Task {
	dirs, err := files.ReadDir(".")
	if err != nil {
		panic(err)
	}
	var out []audit.Task
	for _, d := range dirs {
		read := func(name string) string {
			b, err := files.ReadFile(d.Name() + "/" + name)
			if err != nil {
				panic(err)
			}
			return string(b)
		}
		title, text, _ := strings.Cut(read("task.md"), "\n")
		out = append(out, audit.Task{ID: d.Name()[2:], Title: title, Text: strings.TrimSpace(text), Start: read("start.yaml"),
			Reference: read("reference.yaml"), Grader: read("grader.yaml"), Goals: read("goals.yaml")})
	}
	return out
}
