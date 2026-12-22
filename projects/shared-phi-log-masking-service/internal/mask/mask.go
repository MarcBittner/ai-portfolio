// Package mask finds protected health information in log lines and replaces it according to a team's policy.
package mask

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"regexp"
	"slices"
	"sort"
	"strings"
)

type Policy struct {
	Detect     []string `json:"detect"`
	Replace    string   `json:"replace"`
	SkipFields []string `json:"skip_fields"`
}

type Match struct {
	Kind       string `json:"kind"`
	Field      string `json:"field,omitempty"`
	start, end int
}

type detector struct {
	kind string
	re   *regexp.Regexp
}

// Character classes follow the CMS Medicare Beneficiary Identifier format: the letters S, L, O, I, B and Z never appear.
const (
	mbiA  = `[AC-HJKMNP-RT-Y]`
	mbiAN = `[0-9AC-HJKMNP-RT-Y]`
	mbi   = `(?i)\b[1-9]` + mbiA + mbiAN + `[0-9]-?` + mbiA + mbiAN + `[0-9]-?` + mbiA + mbiA + `[0-9]{2}\b`
)

var detectors = []detector{
	{"mbi", regexp.MustCompile(mbi)},
	{"ssn", regexp.MustCompile(`\b\d{3}-\d{2}-\d{4}\b`)},
	{"dob", regexp.MustCompile(`(?i)\b(?:dob|birth_?date|date_?of_?birth)["']?\s*[=:]\s*["']?(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})`)},
	{"email", regexp.MustCompile(`\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b`)},
}

var Kinds = []string{"mbi", "ssn", "dob", "email"}

var fieldBefore = regexp.MustCompile(`([A-Za-z_][A-Za-z0-9_]*)["']?\s*[=:]\s*(?:"[^"]*|'[^']*|[^\s"',]*)$`)

type Masker struct{ key []byte }

func New(key []byte) *Masker { return &Masker{key: key} }

// Find returns every value of the given kinds, whether or not a policy would mask it.
func Find(line string, kinds []string) []Match {
	var out []Match
	for _, d := range detectors {
		if !slices.Contains(kinds, d.kind) {
			continue
		}
		for _, loc := range d.re.FindAllStringSubmatchIndex(line, -1) {
			start, end := loc[0], loc[1]
			if len(loc) > 2 {
				start, end = loc[2], loc[3]
			}
			m := Match{Kind: d.kind, start: start, end: end}
			if f := fieldBefore.FindStringSubmatch(line[:start]); f != nil {
				m.Field = f[1]
			}
			out = append(out, m)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].start < out[j].start })
	keep := out[:0]
	last := 0
	for _, m := range out {
		if m.start >= last {
			keep = append(keep, m)
			last = m.end
		}
	}
	return keep
}

func (p Policy) skips(field string) bool {
	return field != "" && slices.ContainsFunc(p.SkipFields, func(s string) bool { return strings.EqualFold(s, field) })
}

// Line returns the masked line and the values that were replaced.
func (m *Masker) Line(line string, p Policy) (string, []Match) {
	var b strings.Builder
	var done []Match
	last := 0
	for _, hit := range Find(line, p.Detect) {
		if p.skips(hit.Field) {
			continue
		}
		b.WriteString(line[last:hit.start])
		b.WriteString(m.replacement(hit.Kind, line[hit.start:hit.end], p.Replace))
		last = hit.end
		done = append(done, hit)
	}
	b.WriteString(line[last:])
	return b.String(), done
}

func (m *Masker) replacement(kind, value, mode string) string {
	label := strings.ToUpper(kind)
	if mode != "token" {
		return "[" + label + "]"
	}
	h := hmac.New(sha256.New, m.key)
	h.Write([]byte(kind + ":" + strings.ToUpper(strings.ReplaceAll(value, "-", ""))))
	return "[" + label + ":" + hex.EncodeToString(h.Sum(nil))[:8] + "]"
}
