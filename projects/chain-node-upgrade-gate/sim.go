package main

import (
	"fmt"
	"strings"
)

const (
	oldVersion     = "v1.14.2"
	newVersion     = "v1.15.0"
	nodeCount      = 6
	blocksPerCheck = 6
	gateDeadline   = 8
	soakChecks     = 4
	startHead      = 4_812_000
)

var batches = [][]int{{0}, {1, 2}, {3, 4}, {5}}

type release struct {
	ID    string `json:"id"`
	Label string `json:"label"`
}

var releases = []release{
	{"stall", "v1.15.0 that stops importing blocks"},
	{"peers", "v1.15.0 that loses its peers"},
	{"fork", "v1.15.0 that computes blocks differently"},
	{"good", "v1.15.0 with no fault"},
}

type Node struct {
	Name      string `json:"name"`
	Version   string `json:"version"`
	InService bool   `json:"inService"`
	Observation
	passes int
	age    int
}

type Frame struct {
	Check          int    `json:"check"`
	Head           int    `json:"head"`
	Event          string `json:"event"`
	Nodes          []Node `json:"nodes"`
	BadReadsPct    int    `json:"badReadsPct"`
	IndexerBehind  int    `json:"indexerBehind"`
	IndexerBadRows int    `json:"indexerBadRows"`
}

type Incident struct {
	Title    string   `json:"title"`
	Evidence []string `json:"evidence"`
	Action   string   `json:"action"`
}

type Run struct {
	Release        string   `json:"release"`
	Gate           string   `json:"gate"`
	Outcome        string   `json:"outcome"`
	NodesOnNew     int      `json:"nodesOnNew"`
	WorstBadReads  int      `json:"worstBadReadsPct"`
	IndexerBadRows int      `json:"indexerBadRows"`
	MinInService   int      `json:"minInService"`
	Frames         []Frame  `json:"frames"`
	Incident       Incident `json:"incident"`
}

type sim struct {
	release string
	gate    string
	head    int
	check   int
	badRows int
	nodes   []*Node
	run     Run
}

func healthy() Observation { return Observation{HTTPUp: true, Peers: 25, HashMatch: true} }

func wrongData(n *Node) bool { return n.Behind > maxBlocksBehind || !n.HashMatch }

func (s *sim) restart(i int, version string) {
	n := s.nodes[i]
	n.Version, n.InService, n.passes, n.age = version, false, 0, 0
	n.Observation = Observation{Peers: 0, Behind: 2 * blocksPerCheck, Syncing: true, HashMatch: true}
}

func (s *sim) advance(n *Node) {
	n.age++
	n.HTTPUp = true
	bad := n.Version == newVersion && s.release != "good"
	switch {
	case bad && s.release == "stall":
		// The client says it is not syncing although its height is frozen.
		n.Syncing, n.Peers = false, 25
		n.Behind += blocksPerCheck
	case bad && s.release == "peers":
		n.Syncing, n.Peers = false, 2
		n.Behind += blocksPerCheck / 2
	case bad && s.release == "fork":
		n.Syncing, n.Peers, n.Behind, n.HashMatch = false, 25, 0, false
	default:
		n.Peers, n.HashMatch = 25, true
		n.Behind = max(0, n.Behind-2*blocksPerCheck)
		n.Syncing = n.Behind > 0
	}
}

// step runs one round of health checks and records what users were served.
func (s *sim) step(event string, replacing []int) {
	s.check++
	s.head += blocksPerCheck
	for _, n := range s.nodes {
		if n.age >= 0 {
			s.advance(n)
		}
	}
	for _, i := range replacing {
		n := s.nodes[i]
		if len(failures(s.gate, n.Observation)) == 0 {
			n.passes++
		} else {
			n.passes = 0
		}
		need := 1
		if s.gate == gateChain {
			need = passesNeeded
		}
		if n.passes >= need {
			n.InService = true
		}
	}
	s.record(event)
}

func (s *sim) record(event string) {
	var serving, wrong, forked, stale int
	for _, n := range s.nodes {
		if !n.InService {
			continue
		}
		serving++
		if wrongData(n) {
			wrong++
		}
		if !n.HashMatch {
			forked++
		}
		stale = max(stale, n.Behind)
	}
	pct := 0
	if serving > 0 {
		pct = (wrong*100 + serving/2) / serving
		s.badRows += blocksPerCheck * forked / serving
	}
	f := Frame{Check: s.check, Head: s.head, Event: event, BadReadsPct: pct, IndexerBehind: stale, IndexerBadRows: s.badRows}
	for _, n := range s.nodes {
		f.Nodes = append(f.Nodes, *n)
	}
	s.run.Frames = append(s.run.Frames, f)
	s.run.WorstBadReads = max(s.run.WorstBadReads, pct)
	s.run.MinInService = min(s.run.MinInService, serving)
	s.run.IndexerBadRows = s.badRows
}

func (s *sim) allInService(idx []int) bool {
	for _, i := range idx {
		if !s.nodes[i].InService {
			return false
		}
	}
	return true
}

func names(s *sim, idx []int) string {
	var out []string
	for _, i := range idx {
		out = append(out, s.nodes[i].Name)
	}
	return strings.Join(out, ", ")
}

// replace restarts a batch on a version and waits for the gate to admit it.
func (s *sim) replace(batch []int, version, verb string) bool {
	for _, i := range batch {
		s.restart(i, version)
	}
	label := fmt.Sprintf("%s %s on %s", verb, names(s, batch), version)
	for t := 0; t < gateDeadline; t++ {
		s.step(label, batch)
		if s.allInService(batch) {
			return true
		}
		label = "Waiting for " + names(s, batch) + " to pass the gate"
	}
	return false
}

func simulate(releaseID, gate string) Run {
	s := &sim{release: releaseID, gate: gate, head: startHead,
		run: Run{Release: releaseID, Gate: gate, MinInService: nodeCount}}
	for i := 0; i < nodeCount; i++ {
		s.nodes = append(s.nodes, &Node{Name: fmt.Sprintf("rpc-%d", i), Version: oldVersion, InService: true, Observation: healthy()})
	}
	s.record("Before the upgrade: six nodes on " + oldVersion)

	for b, batch := range batches {
		if s.replace(batch, newVersion, "Restarting") {
			continue
		}
		evidence := s.evidence(batch)
		s.replace(batch, oldVersion, "Rolling back")
		s.run.Outcome = "rolled back"
		s.run.Incident = Incident{
			Title:    fmt.Sprintf("Upgrade stopped at batch %d of %d and rolled back", b+1, len(batches)),
			Evidence: evidence,
			Action:   "The failed nodes never took traffic and are back on " + oldVersion + ". Hold the release and attach this evidence to the report to the client team.",
		}
		s.finish()
		return s.run
	}
	for t := 0; t < soakChecks; t++ {
		s.step("All batches done, watching the fleet", nil)
	}
	s.run.Outcome = "completed"
	s.finish()
	var bad []int
	for i, n := range s.nodes {
		if wrongData(n) {
			bad = append(bad, i)
		}
	}
	if len(bad) > 0 {
		s.run.Incident = Incident{
			Title:    "The rollout reported success and users are getting wrong chain data",
			Evidence: s.evidence(bad),
			Action:   "Take these nodes out of the load balancer, roll back to " + oldVersion + " and re-index the affected blocks. Change the gate to chain checks before the next upgrade.",
		}
	} else {
		s.run.Incident = Incident{Title: "No incident", Evidence: []string{"Every node is at the chain head, has its peers and agrees with the reference node."}, Action: "Nothing to do."}
	}
	return s.run
}

func (s *sim) finish() {
	for _, n := range s.nodes {
		if n.Version == newVersion {
			s.run.NodesOnNew++
		}
	}
}

func (s *sim) evidence(idx []int) []string {
	var out []string
	for _, i := range idx {
		n := s.nodes[i]
		why := failures(gateChain, n.Observation)
		out = append(out, fmt.Sprintf("%s (%s): RPC answers, but %s", n.Name, n.Version, strings.Join(why, "; ")))
	}
	return out
}
