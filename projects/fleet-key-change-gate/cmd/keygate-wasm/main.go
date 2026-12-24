//go:build js && wasm

// The gate as WebAssembly: the page checks a plan in the browser tab, with the code of the command.
package main

import (
	"syscall/js"
	"time"

	"fleetgate/internal/gate"
)

func main() {
	js.Global().Set("keygateCheck", js.FuncOf(func(_ js.Value, args []js.Value) any {
		if len(args) != 3 {
			return map[string]any{"error": "keygateCheck(plan, fleet, now)"}
		}
		now, err := time.Parse(time.RFC3339, args[2].String())
		if err != nil {
			return map[string]any{"error": "now is not RFC 3339"}
		}
		_, raw, err := gate.Run([]byte(args[0].String()), args[1].String(), gate.Options{Now: now})
		if err != nil {
			return map[string]any{"error": err.Error()}
		}
		return map[string]any{"report": string(raw)}
	}))
	select {}
}
