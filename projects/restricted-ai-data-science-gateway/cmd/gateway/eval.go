package main

import (
	"fmt"

	"gateway/internal/gw"
)

func runEval() int {
	fails := 0
	for _, mode := range []string{gw.ModeOff, gw.ModeSchemaOnly, gw.ModeRedacted} {
		for name, d := range gw.Datasets() {
			g := gw.New("")
			_ = g.SetMode("growth-experiments", mode)
			res, _ := g.Assist(gw.Request{Workspace: "growth-experiments", Dataset: name, Language: "r", Ask: "average by group"})
			leaks := g.Leaks(d, res.Sent+res.Code)
			ok := len(leaks) == 0 && (mode != gw.ModeOff || res.Sent == "")
			fmt.Printf("%-12s %-17s leaks=%d ok=%v\n", mode, name, len(leaks), ok)
			if !ok {
				fails++
			}
		}
	}
	if fails > 0 {
		return 1
	}
	return 0
}
