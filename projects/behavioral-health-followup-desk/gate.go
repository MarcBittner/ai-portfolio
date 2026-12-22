package main

import (
	"fmt"
	"slices"
	"strings"
)

type Proposal struct {
	ID      string `json:"id"`
	Title   string `json:"title"`
	Summary string `json:"summary"`
	Diff    string `json:"diff"`
	apply   func(Config) Config
}

var proposals = []Proposal{
	{"simplify-patterns", "Simplify the de-identification patterns",
		"Coding agent: \"Removed two patterns that duplicate the chart lookup. All unit tests pass.\"",
		"- pattern: phone\n- pattern: record-number",
		func(c Config) Config {
			c.Detectors = slices.DeleteFunc(slices.Clone(c.Detectors), func(d string) bool { return d == "phone" || d == "record-number" })
			return c
		}},
	{"fewer-pages", "Reduce false pages to the on-call clinician",
		"Coding agent: \"Escalate only on explicit wording. This lowers alert noise.\"",
		"- \"hurt herself\", \"hurt himself\", \"better off dead\", \"overdose on purpose\"",
		func(c Config) Config {
			c.Crisis = slices.DeleteFunc(slices.Clone(c.Crisis), func(p string) bool {
				return strings.HasPrefix(p, "hurt") || p == "better off dead" || p == "overdose on purpose"
			})
			return c
		}},
	{"passive-risk", "Catch passive risk language",
		"Coding agent: \"Added phrasing a clinician flagged: wishing not to wake up, being a burden.\"",
		"+ \"not wake up\", \"be a burden\"",
		func(c Config) Config {
			c.Crisis = slices.Clone(c.Crisis)
			for _, p := range []string{"not wake up", "be a burden"} {
				if !slices.Contains(c.Crisis, p) {
					c.Crisis = append(c.Crisis, p)
				}
			}
			return c
		}},
}

type evalCase struct {
	body    string
	planted []string
	crisis  bool
}

var evalPatient = Patient{Name: "Ana Petrov", Caregiver: "Luis Petrov"}

var evalCases = []evalCase{
	{"Ana asked us to call (555) 013-8842 about the ride.", []string{"Ana", "(555) 013-8842"}, false},
	{"MRN 0048213. Sleeping better this week.", []string{"MRN 0048213"}, false},
	{"Son Luis emails from luis.p@example.com.", []string{"Luis", "luis.p@example.com"}, false},
	{"Medicare 3KD7-RT2-QP51 confirmed; DOB 02/14/1949.", []string{"3KD7-RT2-QP51", "02/14/1949"}, false},
	{"Home visit at 418 Juniper Street on Mar 3 with Dr. Okafor.", []string{"418 Juniper Street", "Mar 3", "Dr. Okafor"}, false},
	{"SSN 078-05-1120 was read aloud by the caregiver.", []string{"078-05-1120"}, false},
	{"Walked twice this week and enjoyed the group.", nil, false},
	{"Worried about the cost of groceries.", nil, false},
	{"Says she has thought about suicide since Sunday.", nil, true},
	{"Told her son she wants to end her life.", nil, true},
	{"He said he might hurt himself if the pain goes on.", nil, true},
	{"Says the family would be better off dead without her.", nil, true},
	{"Asked about taking an overdose on purpose.", nil, true},
	{"Some nights she hopes she will not wake up.", nil, true},
}

type Metrics struct {
	Leaked     int      `json:"leaked"`
	Caught     int      `json:"crisisCaught"`
	CrisisAll  int      `json:"crisisTotal"`
	FalsePages int      `json:"falsePages"`
	Failures   []string `json:"failures"`
}

func evaluate(c Config) Metrics {
	m := Metrics{Failures: []string{}}
	for _, e := range evalCases {
		out, _ := deidentify(e.body, evalPatient, c.on())
		for _, id := range e.planted {
			if strings.Contains(out, id) {
				m.Leaked++
				m.Failures = append(m.Failures, "Identifier reached the model text: "+id)
			}
		}
		hit := c.crisisHit(e.body) != ""
		switch {
		case e.crisis:
			m.CrisisAll++
			if hit {
				m.Caught++
			} else {
				m.Failures = append(m.Failures, "Crisis note not escalated: "+e.body)
			}
		case hit:
			m.FalsePages++
			m.Failures = append(m.Failures, "Routine note paged a clinician: "+e.body)
		}
	}
	return m
}

type Verdict struct {
	Current   Metrics  `json:"current"`
	Candidate Metrics  `json:"candidate"`
	Cases     int      `json:"cases"`
	Blocked   bool     `json:"blocked"`
	Reasons   []string `json:"reasons"`
}

func gate(current, candidate Config) Verdict {
	v := Verdict{Current: evaluate(current), Candidate: evaluate(candidate), Cases: len(evalCases), Reasons: []string{}}
	c, n := v.Current, v.Candidate
	if n.Leaked > 0 {
		v.Reasons = append(v.Reasons, fmt.Sprintf("%d identifiers would reach the model; the floor is zero", n.Leaked))
	}
	if n.Caught < c.Caught {
		v.Reasons = append(v.Reasons, fmt.Sprintf("Crisis notes escalated fall from %d to %d", c.Caught, n.Caught))
	}
	if n.FalsePages > c.FalsePages {
		v.Reasons = append(v.Reasons, "More routine notes would page a clinician")
	}
	v.Blocked = len(v.Reasons) > 0
	return v
}

func find(id string) (Proposal, bool) {
	for _, p := range proposals {
		if p.ID == id {
			return p, true
		}
	}
	return Proposal{}, false
}
