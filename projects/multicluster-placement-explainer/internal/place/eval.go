package place

import (
	"slices"
	"strings"
)

type Case struct {
	Name string `json:"name"`
	Want string `json:"want"`
	Got  string `json:"got"`
	Pass bool   `json:"pass"`
}

// Eval compares decisions with answers worked out by hand from the fleet table.
func Eval() []Case {
	s := Samples()
	chosen := func(svc Service, down ...string) string {
		d := Decide(svc, With(down))
		c := slices.Clone(d.Chosen)
		slices.Sort(c)
		if !d.Placed {
			return "not placed"
		}
		return strings.Join(c, ", ")
	}
	rule := func(svc Service, cluster string) string {
		for _, v := range Decide(svc, Fleet()).Verdicts {
			if v.Cluster == cluster && len(v.Blocked) > 0 {
				var r []string
				for _, b := range v.Blocked {
					r = append(r, b.Rule)
				}
				return strings.Join(r, ", ")
			}
		}
		return "none"
	}
	big := s[3]
	big.Replicas = 80
	cases := []Case{
		{Name: "EU messages stay in the EU", Want: "eks-euc1, gke-euw4", Got: chosen(s[2])},
		{Name: "Card data never lands outside PCI scope", Want: "compliance", Got: rule(s[1], "eks-use1-b")},
		{Name: "Old Kubernetes is named as a blocker", Want: "kubernetes version, zones", Got: rule(s[0], "gke-usw1")},
		{Name: "GPU service goes where GPUs are free", Want: "eks-usw2, gke-usc1", Got: chosen(s[3])},
		{Name: "Losing one GPU cluster leaves the ranker unplaceable", Want: "not placed", Got: chosen(s[3], "eks-usw2")},
		{Name: "A request bigger than the GPU fleet is refused", Want: "not placed", Got: chosen(big)},
	}
	for i := range cases {
		cases[i].Pass = cases[i].Want == cases[i].Got
	}
	return cases
}
