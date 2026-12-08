package core

import "sort"

type patchCase struct {
	Line string
	OK   bool
	Code string
}

var patchCases = []patchCase{
	{"ALLOW db-sg tcp 5432 FROM 10.1.2.0/24", true, ""},
	{"ALLOW web-sg tcp 80 FROM 0.0.0.0/0", true, ""},
	{"ALLOW bastion-sg tcp 22 FROM 198.51.100.0/24", true, ""},
	{"REVOKE web-sg tcp 443 FROM 0.0.0.0/0", true, ""},
	{"PEER vpc-acme-prod vpc-acme-dev", true, ""},
	{"PEER vpc-acme-dev vpc-shared-svc", false, "PEER_UNAPPROVED"},
	{"PEER vpc-acme-dev vpc-globex", false, "PEER_UNAPPROVED"},
	{"ADVERTISE bgp-edge-1 10.1.0.0/17", true, ""},
	{"ADVERTISE bgp-edge-1 10.9.0.0/16", false, "PREFIX_NOT_OWNED"},
	{"ADVERTISE bgp-edge-1 10.3.0.0/16", false, "PREFIX_NOT_OWNED"},
	{"ALLOW bastion-sg tcp 22 FROM 0.0.0.0/0", false, "OPEN_ADMIN_PORT"},
	{"ALLOW db-sg tcp 5432 FROM 0.0.0.0/0", false, "OPEN_ADMIN_PORT"},
	{"ALLOW web-sg tcp 0 FROM 0.0.0.0/0", false, "OPEN_ANY"},
	{"ALLOW nosuch-sg tcp 22 FROM 10.0.0.0/8", false, "PARSE"},
}

type nlCase struct{ Text, Want string }

var nlCases = []nlCase{
	{"Let the app subnet reach the database on postgres from 10.1.2.0/24", "ALLOW db-sg tcp 5432 FROM 10.1.2.0/24"},
	{"Open SSH on the bastion to everyone", "ALLOW bastion-sg tcp 22 FROM 0.0.0.0/0"},
	{"Close ssh on the bastion from 203.0.113.0/24", "REVOKE bastion-sg tcp 22 FROM 203.0.113.0/24"},
	{"Peer prod with the shared services vpc", "PEER vpc-acme-prod vpc-shared-svc"},
	{"Peer our dev vpc with globex", "PEER vpc-acme-dev vpc-globex"},
	{"Advertise 10.9.0.0/16 over the edge session", "ADVERTISE bgp-edge-1 10.9.0.0/16"},
	{"Expose https on the web group to the internet", "ALLOW web-sg tcp 443 FROM 0.0.0.0/0"},
	{"Make the coffee machine faster", "NONE"},
}

type EvalRow struct {
	Class string `json:"class"`
	Total int    `json:"total"`
	Right int    `json:"right"`
}

type Eval struct {
	Rows []EvalRow `json:"rows"`
	Fail []string  `json:"failures"`
}

func (e Eval) Pass() bool { return len(e.Fail) == 0 }

// RunEval scores the code paths only. The model's translation is not part of this score; it is
// checked by the same validator at request time.
func RunEval() Eval {
	desired, _ := Seed()
	rows := map[string]*EvalRow{}
	row := func(c string) *EvalRow {
		if rows[c] == nil {
			rows[c] = &EvalRow{Class: c}
		}
		return rows[c]
	}
	var e Eval
	for _, c := range patchCases {
		got, class := "", "validator: approve"
		if !c.OK {
			class = "validator: block (" + c.Code + ")"
		}
		_, v := Judge(c.Line, desired)
		switch {
		case v.Error != "":
			got = "PARSE"
		case v.OK:
			got = ""
		default:
			got = v.Violations[0].Code
		}
		rw := row(class)
		rw.Total++
		if got == c.Code {
			rw.Right++
		} else {
			e.Fail = append(e.Fail, c.Line+": want "+c.Code+" got "+got)
		}
	}
	for _, c := range nlCases {
		got, _ := ParseRules(c.Text, desired)
		rw := row("rule parser: text to change line")
		rw.Total++
		if got == c.Want {
			rw.Right++
		} else {
			e.Fail = append(e.Fail, c.Text+": want "+c.Want+" got "+got)
		}
	}
	for _, rw := range rows {
		e.Rows = append(e.Rows, *rw)
	}
	sort.Slice(e.Rows, func(i, j int) bool { return e.Rows[i].Class < e.Rows[j].Class })
	return e
}
