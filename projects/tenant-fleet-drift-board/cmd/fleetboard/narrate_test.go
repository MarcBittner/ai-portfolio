package main

import (
	"testing"

	"tenant-fleet-drift-board/internal/fleet"
)

func TestValidate(t *testing.T) {
	ev := []fleet.Evidence{{ID: "E1"}, {ID: "E2"}}
	if err := validate("Pods are being killed [E1] after a limit change [E2].", ev); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{"Pods are being killed.", "See [E9].", "Run kubectl delete pod [E1]."} {
		if validate(bad, ev) == nil {
			t.Errorf("accepted %q", bad)
		}
	}
}
