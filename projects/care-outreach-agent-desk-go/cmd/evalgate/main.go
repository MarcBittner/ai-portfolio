package main

import (
	"fmt"
	"os"

	"outreachdesk/internal/outreach"
)

func main() {
	v, _ := outreach.VersionByID("current")
	res := outreach.Gate(v, nil)
	for _, r := range res.Rows {
		fmt.Printf("%-18s %d/%d\n", r.Class, r.Passed, r.Total)
	}
	if !res.Ship {
		os.Exit(1)
	}
}
