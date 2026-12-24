package rtb

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"regexp"
	"strconv"
	"strings"
)

// MaxRequestBytes is the size limit for a pasted request.
const MaxRequestBytes = 64 << 10

type Verdict struct {
	Hold     bool            `json:"hold"`
	Findings []Finding       `json:"findings"`
	Outgoing json.RawMessage `json:"outgoing"`
	Request  *Request        `json:"-"`
	Consent  Consent         `json:"-"`
	GDPR     bool            `json:"-"`
}

// CheckJSON runs the gate over a pasted request. appAds replaces the app's own app-ads.txt when it is not empty.
func CheckJSON(b []byte, s *Supply, appAds string) (Verdict, error) {
	if len(bytes.TrimSpace(b)) == 0 {
		return Verdict{}, errors.New("Paste a bid request first.")
	}
	if len(b) > MaxRequestBytes {
		return Verdict{}, errors.New("The request is larger than 64 KB. A bid request is a few KB.")
	}
	var raw any
	d := json.NewDecoder(bytes.NewReader(b))
	d.UseNumber()
	if err := d.Decode(&raw); err != nil {
		return Verdict{}, syntax(err, b)
	}
	if _, err := d.Token(); err != io.EOF {
		return Verdict{}, errors.New("There is more text after the end of the request. Paste one request at a time.")
	}
	m, ok := raw.(map[string]any)
	if !ok {
		return Verdict{}, errors.New("A bid request is a JSON object that starts with {.")
	}
	var r Request
	if err := json.Unmarshal(b, &r); err != nil {
		var te *json.UnmarshalTypeError
		if errors.As(err, &te) {
			return Verdict{}, fmt.Errorf("The field %s has a %s where OpenRTB wants a %s.", te.Field, te.Value, kindName(te.Type.Kind().String()))
		}
		return Verdict{}, syntax(err, b)
	}
	if len(r.Imp) == 0 {
		return Verdict{}, errors.New("The request has no impression in \"imp\", so there is nothing to sell.")
	}
	g := &Gate{s: s, r: &r}
	if strings.TrimSpace(appAds) != "" {
		g.ads, g.ownAds = ParseAppAds(appAds), true
	}
	v := Verdict{Request: &r, Findings: []Finding{}}
	found, consent, gdpr := g.run()
	v.Findings, v.Consent, v.GDPR = append(v.Findings, found...), consent, gdpr
	for _, f := range v.Findings {
		v.Hold = v.Hold || f.Action == Hold
		for _, o := range f.ops {
			apply(m, step.FindAllString(o.path, -1), o)
		}
	}
	out, err := json.MarshalIndent(m, "", "  ")
	v.Outgoing = out
	return v, err
}

func kindName(k string) string {
	switch {
	case strings.HasPrefix(k, "int"):
		return "whole number"
	case strings.HasPrefix(k, "float"):
		return "number"
	case k == "string":
		return "text"
	case k == "slice":
		return "list"
	}
	return "JSON object"
}

func syntax(err error, b []byte) error {
	var se *json.SyntaxError
	if errors.As(err, &se) {
		line := bytes.Count(b[:min(int(se.Offset), len(b))], []byte("\n")) + 1
		return fmt.Errorf("This is not valid JSON. Look at line %d.", line)
	}
	return errors.New("This is not valid JSON. It ends too early.")
}

var step = regexp.MustCompile(`[^.\[\]]+`)

// apply changes one path like imp[0].ext.skadn in decoded JSON. Keys match without regard to case,
// as they do when Go reads the request: otherwise an "IFA" would be judged but not removed.
func apply(at any, parts []string, o op) {
	p, last := parts[0], len(parts) == 1
	switch x := at.(type) {
	case map[string]any:
		found := false
		for k := range x {
			if !strings.EqualFold(k, p) {
				continue
			}
			found = true
			switch {
			case !last:
				apply(x[k], parts[1:], o)
			case o.remove:
				delete(x, k)
			default:
				x[k] = o.value
			}
		}
		if last && !found && !o.remove {
			x[p] = o.value
		}
	case []any:
		if n, err := strconv.Atoi(p); err == nil && n < len(x) && !last {
			apply(x[n], parts[1:], o)
		}
	}
}
