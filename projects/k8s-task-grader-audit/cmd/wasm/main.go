//go:build js && wasm

// Command wasm gives the page two functions: the sample tasks and the audit. Nothing leaves the browser.
package main

import (
	"encoding/json"
	"syscall/js"

	"graderaudit/internal/audit"
	"graderaudit/samples"
)

func reply(v any) string {
	b, err := json.Marshal(v)
	if err != nil {
		return `{"problem":{"where":"page","message":"the result could not be written"}}`
	}
	return string(b)
}

func run(input string) (out string) {
	defer func() {
		if recover() != nil {
			out = reply(audit.Result{Problem: &audit.Problem{Where: "page", Message: "This task broke the checker. Please simplify it and try again."}})
		}
	}()
	var t audit.Task
	if err := json.Unmarshal([]byte(input), &t); err != nil {
		return reply(audit.Result{Problem: &audit.Problem{Where: "page", Message: "the task could not be read"}})
	}
	return reply(audit.Audit(t))
}

func main() {
	js.Global().Set("graderSamples", js.FuncOf(func(js.Value, []js.Value) any { return reply(samples.All()) }))
	js.Global().Set("graderAudit", js.FuncOf(func(_ js.Value, args []js.Value) any { return run(args[0].String()) }))
	select {}
}
