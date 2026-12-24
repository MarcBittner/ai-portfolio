//go:build ignore

// Prints the roster for make-plans.py.
package main

import (
	"encoding/json"
	"os"

	"fleetgate/internal/roster"
)

func main() {
	json.NewEncoder(os.Stdout).Encode(roster.All())
}
