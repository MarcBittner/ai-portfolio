package main

import (
	"fmt"
	"regexp"
	"sort"
	"strings"
)

type Patient struct {
	Name      string `json:"name"`
	DOB       string `json:"dob"`
	MemberID  string `json:"memberId"`
	Phone     string `json:"phone"`
	Caregiver string `json:"caregiver,omitempty"`
}

type detector struct {
	name, label string
	re          *regexp.Regexp
}

var detectors = []detector{
	{"email", "EMAIL", regexp.MustCompile(`[\w.+-]+@[\w-]+\.[\w.]*\w`)},
	{"medicare-id", "MEMBER_ID", regexp.MustCompile(`\b[1-9][A-Z][A-Z0-9]\d-?[A-Z][A-Z0-9]\d-?[A-Z]{2}\d{2}\b`)},
	{"ssn", "SSN", regexp.MustCompile(`\b\d{3}-\d{2}-\d{4}\b`)},
	{"record-number", "RECORD", regexp.MustCompile(`\bMRN[ :#]*\d{5,}\b`)},
	{"phone", "PHONE", regexp.MustCompile(`(\(\d{3}\) ?|\b\d{3}[-. ])\d{3}[-. ]\d{4}\b`)},
	{"address", "ADDRESS", regexp.MustCompile(`\b\d{1,5} [A-Z][a-z]+ (Street|St|Avenue|Ave|Road|Rd|Lane|Drive|Court)\b\.?`)},
	{"date", "DATE", regexp.MustCompile(`\b((Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]* )?(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2}(, \d{4})?\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b`)},
	{"clinician-name", "CLINICIAN", regexp.MustCompile(`\bDr\. [A-Z][a-z]+\b`)},
}

func detectorNames() []string {
	out := []string{"chart-names"}
	for _, d := range detectors {
		out = append(out, d.name)
	}
	return out
}

type Replaced struct {
	Token string `json:"token"`
	Value string `json:"value"`
}

// deidentify swaps identifiers for tokens. The token map never leaves the server's own boundary.
func deidentify(note string, p Patient, on map[string]bool) (string, []Replaced) {
	var found []Replaced
	seen := map[string]string{}
	count := map[string]int{}
	token := func(label, value string) string {
		if t, ok := seen[value]; ok {
			return t
		}
		count[label]++
		t := fmt.Sprintf("[%s_%d]", label, count[label])
		seen[value] = t
		found = append(found, Replaced{t, value})
		return t
	}
	text := note
	for _, d := range detectors {
		if on[d.name] {
			text = d.re.ReplaceAllStringFunc(text, func(v string) string { return token(d.label, v) })
		}
	}
	if on["chart-names"] {
		for _, person := range []struct{ name, label string }{{p.Name, "PATIENT"}, {p.Caregiver, "CAREGIVER"}} {
			parts := strings.Fields(person.name)
			if len(parts) == 0 {
				continue
			}
			forms := append([]string{person.name}, parts...)
			sort.SliceStable(forms, func(i, j int) bool { return len(forms[i]) > len(forms[j]) })
			for _, f := range forms {
				re := regexp.MustCompile(`(?i)\b` + regexp.QuoteMeta(f) + `\b`)
				// Every form of one person's name shares a token.
				text = re.ReplaceAllStringFunc(text, func(string) string {
					t := token(person.label, person.name)
					return t
				})
			}
		}
	}
	return text, found
}

// chartLeak is the second guard before any send: literal chart values, independent of the patterns above.
func chartLeak(text string, p Patient) []string {
	low := strings.ToLower(text)
	var out []string
	check := func(label, v string) {
		if v != "" && strings.Contains(low, strings.ToLower(v)) {
			out = append(out, label)
		}
	}
	for _, n := range append(strings.Fields(p.Name), strings.Fields(p.Caregiver)...) {
		if regexp.MustCompile(`(?i)\b` + regexp.QuoteMeta(n) + `\b`).MatchString(text) {
			out = append(out, "name")
			break
		}
	}
	check("date of birth", p.DOB)
	check("Medicare ID", p.MemberID)
	check("phone", p.Phone)
	return out
}
