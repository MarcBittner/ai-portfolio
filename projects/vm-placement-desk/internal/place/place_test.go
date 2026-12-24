package place

import (
	"strings"
	"testing"
)

func TestSampleFleetRespectsLimits(t *testing.T) {
	f := Sample()
	u := f.Usage()
	for _, h := range f.Hosts {
		if u[h.Name].VCPU > h.Cores*CPUOvercommit || u[h.Name].MemGB > h.MemGB-ReservedMemGB {
			t.Fatalf("%s over limit: %+v", h.Name, u[h.Name])
		}
	}
}

func TestPlaceFiltersAndExplains(t *testing.T) {
	f := Sample()
	d, err := f.Place(VM{Name: "x", VCPU: 4, MemGB: 16, CPULevel: 3, Group: "db-replicas"}, "pack")
	if err != nil {
		t.Fatal(err)
	}
	why := map[string]string{}
	for _, c := range d.Candidates {
		why[c.Host] = c.Rejected
	}
	for host, part := range map[string]string{"host-11": "maintenance", "host-04": "CPU level", "host-01": "anti-affinity"} {
		if !strings.Contains(why[host], part) {
			t.Errorf("%s: %q does not mention %q", host, why[host], part)
		}
	}
	if d.Host == "" || why[d.Host] != "" {
		t.Fatalf("chose %q (%q)", d.Host, why[d.Host])
	}
}

func TestPlaceRefusesBadInput(t *testing.T) {
	f := Sample()
	if _, err := f.Place(VM{VCPU: 1, MemGB: 1}, "nope"); err == nil {
		t.Error("unknown policy accepted")
	}
	if _, err := f.Place(VM{VCPU: 0, MemGB: 1}, "pack"); err == nil {
		t.Error("empty VM accepted")
	}
	d, err := f.Place(VM{VCPU: 1, MemGB: 1000}, "pack")
	if err != nil || d.Host != "" {
		t.Errorf("oversized VM placed on %q, %v", d.Host, err)
	}
}

func TestDrainNeverOvercommitsAndLeavesFleetAlone(t *testing.T) {
	f := Sample()
	before := len(f.Usage())
	for _, p := range Policies {
		plan, err := f.PlanDrain("host-01", p, 2, 25)
		if err != nil {
			t.Fatal(err)
		}
		after := f.Clone()
		moved := map[string]string{}
		for _, m := range plan.Moves {
			moved[m.VM] = m.To
		}
		for i := range after.VMs {
			if to, ok := moved[after.VMs[i].Name]; ok {
				if to == "host-01" || to == "host-11" {
					t.Fatalf("%s moved to %s", after.VMs[i].Name, to)
				}
				after.VMs[i].Host = to
			}
		}
		for _, h := range after.Hosts {
			u := after.Usage()[h.Name]
			if u.VCPU > h.Cores*CPUOvercommit || u.MemGB > h.MemGB-ReservedMemGB {
				t.Fatalf("%s: %s over limit %+v", p, h.Name, u)
			}
		}
		if len(plan.Moves) == 0 || plan.Seconds == 0 {
			t.Fatalf("%s: empty plan", p)
		}
	}
	if f.Hosts[0].State != "active" || len(f.Usage()) != before {
		t.Fatal("planning changed the fleet")
	}
}

func TestCompareAccountsForEveryArrival(t *testing.T) {
	for _, r := range Sample().Compare(120) {
		if r.Placed+r.Refused != 120 {
			t.Errorf("%+v", r)
		}
	}
}

func TestDomainXML(t *testing.T) {
	x := DomainXML(VM{Name: "vm-1", VCPU: 2, MemGB: 4, CPULevel: 3})
	for _, part := range []string{`<domain type="kvm">`, `<memory unit="GiB">4</memory>`, "x86-64-v3"} {
		if !strings.Contains(x, part) {
			t.Errorf("missing %s in %s", part, x)
		}
	}
}

func TestPackingKeepsMoreLargeSlotsThanSpreading(t *testing.T) {
	slots := map[string]int{}
	for _, r := range Sample().Compare(40) {
		slots[r.Policy] = r.LargeSlots
	}
	if slots["pack"] <= slots["spread"] {
		t.Fatal(slots)
	}
}
