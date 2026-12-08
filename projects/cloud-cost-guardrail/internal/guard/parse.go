package guard

import (
	"context"
	"encoding/json"
	"fmt"
	"regexp"
	"strconv"
	"strings"

	"costguard/internal/costs"
	"costguard/internal/llm"
)

type Parsed struct {
	Req    Request
	Source string // "rules" or "model"
	Label  string
	Note   string
	Err    string
}

var reJSON = regexp.MustCompile(`(?s)\{.*\}`)

// num accepts 4 and "4": small models quote their integers.
type num int

func (n *num) UnmarshalJSON(b []byte) error {
	v, err := strconv.Atoi(strings.Trim(string(b), `"`))
	*n = num(v)
	return err
}

var reInst = regexp.MustCompile(`^[a-z]\d[a-z]*\.[a-z0-9]+$`)

func fromModel(text string, e *costs.Env, def string) (Request, error) {
	raw := reJSON.FindString(text)
	if raw == "" {
		return Request{}, fmt.Errorf("no JSON in the model reply")
	}
	var m struct {
		Team     string `json:"team"`
		Instance string `json:"instance"`
		Count    num    `json:"count"`
		Days     num    `json:"days"`
	}
	if err := json.Unmarshal([]byte(raw), &m); err != nil {
		return Request{}, fmt.Errorf("model JSON invalid: %v", err)
	}
	if m.Team == "" {
		m.Team = def
	}
	if _, ok := e.Team(m.Team); !ok {
		return Request{}, fmt.Errorf("model named unknown team %q", m.Team)
	}
	if !reInst.MatchString(strings.ToLower(m.Instance)) {
		return Request{}, fmt.Errorf("model gave a malformed instance type %q", m.Instance)
	}
	return Request{Team: m.Team, Instance: strings.ToLower(m.Instance), Count: int(m.Count), Days: int(m.Days)}, nil
}

// Parse prefers the rules parser. The model is asked in parallel; it is used only
// when the rules cannot read the text, and a disagreement is reported, never followed.
func Parse(ctx context.Context, e *costs.Env, c llm.Chatter, text, viewer, visitor string) Parsed {
	rules, rerr := ParseText(text, viewer)
	p := Parsed{Req: rules, Source: "rules", Label: "Read by the rules parser; no model was used."}
	if c == nil {
		if rerr != nil {
			p.Err = rerr.Error()
		}
		return p
	}
	r, err := c.Chat(ctx, SystemRequest, text, visitor, 60)
	if err != nil || unusable(r) {
		if rerr != nil {
			p.Err = rerr.Error() + "; the model was unavailable too"
		} else {
			p.Note = "The model was unavailable, the rules parser answered."
		}
		return p
	}
	mreq, merr := fromModel(r.Text, e, viewer)
	switch {
	case rerr == nil && merr == nil && mreq != rules:
		p.Note = fmt.Sprintf("The model read it as %s; the rules parser's reading was used.", mreq)
		p.Label = tierLabel(r)
	case rerr == nil:
		p.Label = tierLabel(r)
		p.Note = "The model's reading matches the rules parser."
	case merr == nil:
		p.Req, p.Source, p.Label = mreq, "model", tierLabel(r)
		p.Note = "The rules parser could not read this; the model's structured reading passed validation."
	default:
		p.Err = rerr.Error() + "; model: " + merr.Error()
	}
	return p
}
