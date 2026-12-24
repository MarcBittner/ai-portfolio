//go:build ignore

// Writes plans/fleet.csv: the fleet as it stands before any change.
package main

import (
	"os"
	"time"

	"fleetgate/internal/gate"
	"fleetgate/internal/roster"
)

func main() {
	asOf := time.Date(2026, 3, 2, 12, 0, 0, 0, time.UTC)
	f := gate.Fleet{AsOf: asOf}
	for _, s := range roster.All() {
		f.Rows = append(f.Rows, gate.Holder{Sensor: s.Name, Customer: s.Customer, Uses: s.KeyID, LastUsed: asOf.Add(-2 * time.Second),
			CheckIn: s.CheckIn, RenewsWith: s.KeyID, TakesNewKey: s.Kind != roster.Manual})
	}
	if err := f.Write(os.Stdout); err != nil {
		panic(err)
	}
}
