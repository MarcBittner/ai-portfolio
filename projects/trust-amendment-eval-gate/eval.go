package main

import (
	"errors"
	"slices"
)

type Row struct {
	Case
	Base        Answer `json:"base"`
	Got         Answer `json:"got"`
	BaseOutcome string `json:"baseOutcome"` // right, wrong or review
	Outcome     string `json:"outcome"`
}

type Report struct {
	Rows        []Row    `json:"rows"`
	BaseRight   int      `json:"baseRight"`
	Right       int      `json:"right"`
	Review      int      `json:"review"`
	Regressions []string `json:"regressions"`
	Pass        bool     `json:"pass"`
}

func outcome(c Case, a Answer) string {
	switch {
	case a.Review:
		return "review"
	case a.Value == c.Expected:
		return "right"
	}
	return "wrong"
}

// score gates a candidate: a higher total never pays for a case that newly goes wrong without saying so.
func score(cases []Case, base, got map[string]Answer) Report {
	r := Report{Regressions: []string{}}
	for _, c := range cases {
		key := c.Trust + "/" + c.Field
		row := Row{Case: c, Base: base[key], Got: got[key]}
		row.BaseOutcome, row.Outcome = outcome(c, row.Base), outcome(c, row.Got)
		if row.BaseOutcome == "right" {
			r.BaseRight++
		}
		switch row.Outcome {
		case "right":
			r.Right++
		case "review":
			r.Review++
		case "wrong":
			if row.BaseOutcome != "wrong" {
				r.Regressions = append(r.Regressions, key)
			}
		}
		r.Rows = append(r.Rows, row)
	}
	slices.Sort(r.Regressions)
	r.Pass = len(r.Regressions) == 0
	return r
}

type refusal struct {
	code int
	msg  string
}

func (r refusal) Error() string { return r.msg }

func refuse(code int, msg string) error { return refusal{code, msg} }

func status(err error) int {
	var r refusal
	switch {
	case err == nil:
		return 0
	case errors.As(err, &r):
		return r.code
	}
	return 500
}

// checkCorrection holds a reviewer to the same standard as the model: a live paragraph that says it.
func checkCorrection(trust, field, value, para string) (Field, error) {
	t := findTrust(trust)
	if t == nil {
		return Field{}, refuse(422, "Unknown household.")
	}
	i := slices.IndexFunc(t.Fields, func(f Field) bool { return f.Key == field })
	if i < 0 {
		return Field{}, refuse(422, "Unknown field.")
	}
	f, ops := t.Fields[i], ruleOps(*t)
	for _, d := range t.Docs {
		for _, p := range d.Paras {
			if p.ID != para {
				continue
			}
			if why := dead(*t, ops)[d.ID]; why != "" {
				return f, refuse(409, "The "+d.Title+" is "+why+". It cannot support a value.")
			}
			kind := ops[p.ID].Kind
			if value == none && (kind == "restate" || kind == "remove" && p.Section == f.Section) {
				return f, nil
			}
			said := p.Section == f.Section && value != ""
			if m := reSubstitute.FindStringSubmatch(p.Text); m != nil {
				said = said && value == normalise(f.Kind, m[1])
			} else {
				switch f.Kind {
				case "age":
					said = said && stated(f.Kind, p.Text) == value
				case "money":
					said = said && slices.Contains(reMoney.FindAllString(p.Text, -1), value)
				case "person":
					said = said && reName.MatchString(value) && containsWords(p.Text, value)
				}
			}
			if !said {
				hint := ""
				if f.Kind == "person" {
					hint = " Write the full name as the paragraph does, with capitals."
				}
				return f, refuse(422, "That paragraph does not give this value for Section "+f.Section+"."+hint)
			}
			return f, nil
		}
	}
	return f, refuse(422, "Choose a paragraph from this household's documents.")
}
