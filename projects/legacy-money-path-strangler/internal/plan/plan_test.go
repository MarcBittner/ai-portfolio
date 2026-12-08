package plan

import "testing"

func TestOrderRespectsDependenciesAndRisk(t *testing.T) {
	s, err := Order(Inventory())
	if err != nil || len(s) != 8 {
		t.Fatal(err, len(s))
	}
	pos := map[string]int{}
	for i, x := range s {
		pos[x.Endpoint] = i
	}
	for _, e := range Inventory() {
		for _, n := range e.Needs {
			if pos[n] > pos[e.Name] {
				t.Errorf("%s before its dependency %s", e.Name, n)
			}
		}
	}
	if s[0].Endpoint != "/v1/search/award" || s[7].Endpoint != "/v1/hotel/rebate" {
		t.Errorf("first %s last %s", s[0].Endpoint, s[7].Endpoint)
	}
	if s[0].ID != "S1" || len(s[7].Gate) != 4 || len(s[0].Gate) != 1 {
		t.Errorf("%+v %+v", s[0], s[7])
	}
}

func TestCycle(t *testing.T) {
	_, err := Order([]Endpoint{{Name: "a", Needs: []string{"b"}}, {Name: "b", Needs: []string{"a"}}})
	if err == nil {
		t.Error("cycle accepted")
	}
}
