package onboard

type Case struct {
	Name string `json:"name"`
	Kind string `json:"kind"`
	Want bool   `json:"want_pass"`
	Got  bool   `json:"got_pass"`
}

type KindScore struct {
	Kind  string `json:"kind"`
	Right int    `json:"right"`
	Total int    `json:"total"`
}

type Report struct {
	Cases []Case      `json:"cases"`
	Kinds []KindScore `json:"by_kind"`
	Pass  bool        `json:"pass"`
}

func swap(a, b string) func(*Mapping) {
	return func(m *Mapping) { m.Columns[a], m.Columns[b] = m.Columns[b], m.Columns[a] }
}

// Eval feeds the publish gate labelled mappings, correct and deliberately wrong.
func Eval() Report {
	live := Initial()["granite"]
	labelled := []struct {
		kind, name string
		edit       func(*Mapping)
		want       bool
	}{
		{"correct mapping", "the full fix", func(*Mapping) {}, true},
		{"correct mapping", "health code only", func(m *Mapping) { m.LevelCodes["2"] = "agent" }, true},
		{"correct mapping", "level fix only", func(m *Mapping) { delete(m.LineCodes, "AH") }, true},
		{"columns swapped", "id and upline", swap("producer_id", "upline"), false},
		{"columns swapped", "NPN and id", swap("npn", "producer_id"), false},
		{"columns swapped", "states and lines", swap("states", "lines"), false},
		{"field lost", "no NPN column", func(m *Mapping) { delete(m.Columns, "npn") }, false},
		{"field lost", "id column reused", func(m *Mapping) { m.Columns["upline"] = "AGENT_NO" }, false},
		{"wrong values", "day and month reversed", func(m *Mapping) { m.DateFormat = "DD/MM/YYYY" }, false},
		{"wrong values", "property code dropped", func(m *Mapping) { delete(m.LineCodes, "P") }, false},
		{"wrong values", "level 1 dropped", func(m *Mapping) { delete(m.LevelCodes, "1") }, false},
	}
	rep := Report{Pass: true}
	idx := map[string]int{}
	add := func(kind, name string, want, got bool) {
		rep.Cases = append(rep.Cases, Case{name, kind, want, got})
		i, ok := idx[kind]
		if !ok {
			i = len(rep.Kinds)
			idx[kind] = i
			rep.Kinds = append(rep.Kinds, KindScore{Kind: kind})
		}
		rep.Kinds[i].Total++
		if want == got {
			rep.Kinds[i].Right++
		} else {
			rep.Pass = false
		}
	}
	for _, l := range labelled {
		m := Fixed()
		l.edit(&m)
		add(l.kind, l.name, l.want, Verify("granite", m, &live).OK)
	}
	add("draft without a model", "words the rules know", true, Verify("cedar", Combine("cedar", nil).Mapping, nil).OK)
	add("draft without a model", "bare numbers as levels are left to a person", false, Verify("granite", Combine("granite", nil).Mapping, nil).OK)
	return rep
}
