// Command prerender writes the samples and the first audit, so the page shows a result before the checker has loaded.
package main

import (
	"encoding/json"
	"os"

	"graderaudit/internal/audit"
	"graderaudit/samples"
)

func main() {
	tasks := samples.All()
	if err := json.NewEncoder(os.Stdout).Encode(map[string]any{"samples": tasks, "first": audit.Audit(tasks[0])}); err != nil {
		panic(err)
	}
}
