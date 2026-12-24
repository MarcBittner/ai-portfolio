//go:build js && wasm

// The browser build: one function, called from a web worker.
package main

import (
	"syscall/js"

	"inappqps/desk"
)

func main() {
	d := desk.New()
	js.Global().Set("deskCall", js.FuncOf(func(_ js.Value, args []js.Value) any {
		return d.Call(args[0].String(), args[1].String())
	}))
	select {}
}
