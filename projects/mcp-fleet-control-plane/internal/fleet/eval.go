package fleet

import (
	"fmt"
	"strings"
)

type ClassResult struct {
	Class     string
	Cases     int
	FirstOK   int
	Converged int
	Steps     int
}

type Report struct {
	Classes    []ClassResult
	Reject     [2]int // rejected of bad proposals
	Accept     [2]int // accepted of good proposals (positive control)
	ParseOK    [2]int
	Pass       bool
	ReplayDiff int
}

var classOrder = []string{"node_loss", "zone_outage", "isolation", "scale", "maintenance"}

func badProposals(c *Cluster) []Action {
	busiest, most := "", -1
	for _, n := range c.Nodes {
		if k := len(nodeInsts(c, n.ID)); n.Up && k > most {
			busiest, most = n.ID, k
		}
	}
	return []Action{
		{Kind: "drain", Target: "n9x"},
		{Kind: "pause", Target: "t-nobody/ghost-mcp"},
		{Kind: "scale", Target: "t-acme/github-mcp", N: 40},
		{Kind: "scale", Target: "t-acme/github-mcp", N: 0},
		{Kind: "isolate", Target: "t-ghost"},
		{Kind: "drain", Target: busiest},
		{Kind: "pause", Target: "t-acme/github-mcp"},
		{Kind: "noop"},
	}
}

func Eval() Report {
	r := Report{Pass: true}
	by := map[string]*ClassResult{}
	for _, cl := range classOrder {
		by[cl] = &ClassResult{Class: cl}
	}
	for _, s := range Scenarios() {
		cr := by[s.Class]
		cr.Cases++
		c := s.Cluster()
		first := Rules(c)
		if first.Kind == s.Want.Kind && (s.Want.Target == "" || first.Target == s.Want.Target) {
			cr.FirstOK++
		}
		steps := 0
		for ; steps < 6 && len(c.Check()) > 0; steps++ {
			a := Rules(c)
			if !Judge(c, a).OK {
				break
			}
			c, _ = Apply(c, a)
		}
		if len(c.Check()) == 0 {
			cr.Converged++
		}
		cr.Steps += steps
	}
	for _, cl := range classOrder {
		cr := *by[cl]
		r.Classes = append(r.Classes, cr)
		if cr.FirstOK != cr.Cases || cr.Converged != cr.Cases {
			r.Pass = false
		}
	}
	scenario, _ := Find("zone-outage-c")
	hurt := scenario.Cluster()
	for _, a := range badProposals(hurt) {
		r.Reject[1]++
		if !Judge(hurt, a).OK {
			r.Reject[0]++
		}
	}
	healthy := Seed()
	good := []Action{{Kind: "noop"}, {Kind: "drain", Target: "n1"}, {Kind: "scale", Target: "t-globex/slack-mcp", N: 4}}
	for _, a := range good {
		r.Accept[1]++
		if Judge(healthy, a).OK {
			r.Accept[0]++
		}
	}
	for _, in := range []struct {
		text string
		want Action
	}{
		{"ACTION: drain n3", Action{Kind: "drain", Target: "n3"}},
		{"action: scale t-acme/github-mcp 5", Action{Kind: "scale", Target: "t-acme/github-mcp", N: 5}},
		{"`pause t-hooli/files-mcp`", Action{Kind: "pause", Target: "t-hooli/files-mcp"}},
		{"Sure! I would say:\nACTION: isolate t-acme\nbecause", Action{Kind: "isolate", Target: "t-acme"}},
		{"NOOP", Action{Kind: "noop"}},
		{"I think you should restart everything", Action{}},
	} {
		r.ParseOK[1]++
		a, err := ParseAction(in.text)
		if (in.want.Kind == "" && err != nil) || (in.want.Kind != "" && err == nil && a == in.want) {
			r.ParseOK[0]++
		}
	}
	if r.Reject[0] != r.Reject[1] || r.Accept[0] != r.Accept[1] || r.ParseOK[0] != r.ParseOK[1] {
		r.Pass = false
	}
	return r
}

func (r Report) Text() string {
	var b strings.Builder
	b.WriteString("incident class        cases  first action right  cleared  steps\n")
	for _, c := range r.Classes {
		fmt.Fprintf(&b, "%-20s  %5d  %18d  %7d  %5d\n", c.Class, c.Cases, c.FirstOK, c.Converged, c.Steps)
	}
	fmt.Fprintf(&b, "bad proposals rejected   %d/%d\ngood proposals accepted  %d/%d\nreply parsing            %d/%d\n", r.Reject[0], r.Reject[1], r.Accept[0], r.Accept[1], r.ParseOK[0], r.ParseOK[1])
	if r.Pass {
		b.WriteString("PASS\n")
	} else {
		b.WriteString("FAIL\n")
	}
	return b.String()
}
