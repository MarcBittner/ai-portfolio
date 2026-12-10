package scale

import "fmt"

type Case struct {
	Name string `json:"name"`
	Want string `json:"want"`
	Got  string `json:"got"`
	Pass bool   `json:"pass"`
}

func firstAction(r Run, action string) int {
	for _, d := range r.Decisions {
		if d.Action == action {
			return d.Minute
		}
	}
	return -1
}

// Eval compares the controller with answers worked out by hand from the model in scale.go.
func Eval() []Case {
	ix, n, p := DefaultIndex(), DefaultNode(), DefaultPolicy()
	runs := map[string]Run{}
	for _, s := range Scenarios() {
		runs[s.ID] = Simulate(s)
	}
	floor, _ := Floor(ix, n, p)
	cases := []Case{
		{Name: "2400 qps at a 150 ms target: 2400 / (400 x (1 - 40/150)) = 8.2, so 9 nodes", Want: "9", Got: fmt.Sprint(Needed(ix, n, p, 2400))},
		{Name: "Floor: 360 GB of shards / (200 GB x 85%) = 2.1, so 3 nodes beat the policy minimum of 2", Want: "3", Got: fmt.Sprint(floor)},
		{Name: "p95 at 900 qps on 3 nodes: 40 / (1 - 0.75) = 160 ms", Want: "160", Got: fmt.Sprint(P95(n, 900, 3))},
		{Name: "Flash spike: first scale-up at minute 20, the minute load jumps", Want: "20", Got: fmt.Sprint(firstAction(runs["flash-spike"], "scale-up"))},
		{Name: "Morning ramp: never more than the 9 nodes the peak needs", Want: "9", Got: fmt.Sprint(runs["morning-ramp"].Summary.PeakNodes)},
		{Name: "Night lull: shrinks to the 3-node disk floor, not the policy minimum of 2", Want: "3", Got: fmt.Sprint(runs["night-lull"].Summary.FinalNodes)},
		{Name: "Disconnected site: stops at the 4-node cap and reports it as blocked", Want: "4 nodes, blocked", Got: fmt.Sprintf("%d nodes, %s", runs["disconnected-site"].Summary.PeakNodes, map[bool]string{true: "blocked", false: "not blocked"}[runs["disconnected-site"].Summary.Blocked > 0])},
	}
	for i := range cases {
		cases[i].Pass = cases[i].Want == cases[i].Got
	}
	return cases
}
