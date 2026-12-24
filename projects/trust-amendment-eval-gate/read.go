package main

import (
	"regexp"
	"slices"
	"strconv"
	"strings"
)

// Op is one thing a paragraph does to the plan. Readers propose ops; resolve.go applies them.
type Op struct {
	Para   string `json:"para"`
	Kind   string `json:"kind"` // set, remove, revoke or restate
	Value  string `json:"value,omitempty"`
	Target string `json:"target,omitempty"`
	Quote  string `json:"quote,omitempty"`
}

var (
	reAge        = regexp.MustCompile(`age (?:of )?([a-z]+(?:-[a-z]+)?|\d+)`)
	rePerson     = regexp.MustCompile(`([A-Z][a-z]+ [A-Z][a-z]+) (?:shall|is to) (?:serve|act)`)
	reName       = regexp.MustCompile(`^[A-Z][a-z]+ [A-Z][a-z]+$`)
	reMoney      = regexp.MustCompile(`\$[\d,]*\d`)
	reSubstitute = regexp.MustCompile(`^Section [\d.]+ is amended by substituting "([^"]+)" for "([^"]+)"`)
	reReplace    = regexp.MustCompile(`^Section [\d.]+ is deleted in its entirety and replaced with the following: (.+)$`)
	reDelete     = regexp.MustCompile(`^Section [\d.]+ is deleted in its entirety\.$`)
	reRevoke     = regexp.MustCompile(`^The (First|Second|Third) Amendment\b.* is (?:hereby )?revoked`)
	reRestate    = regexp.MustCompile(`amended and restated in its entirety`)
)

var units = []string{"zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
	"eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"}
var tens = []string{"twenty", "thirty", "forty", "fifty", "sixty"}

func number(word string) string {
	if _, err := strconv.Atoi(word); err == nil {
		return word
	}
	head, tail, _ := strings.Cut(word, "-")
	if i := slices.Index(tens, head); i >= 0 {
		if tail == "" {
			return strconv.Itoa(20 + 10*i)
		}
		if u := slices.Index(units, tail); u > 0 && u < 10 {
			return strconv.Itoa(20 + 10*i + u)
		}
		return ""
	}
	if u := slices.Index(units, word); u >= 0 {
		return strconv.Itoa(u)
	}
	return ""
}

// stated returns the value a plain sentence gives for a kind of field, or "".
func stated(kind, text string) string {
	switch kind {
	case "age":
		if m := reAge.FindStringSubmatch(text); m != nil {
			return number(m[1])
		}
	case "person":
		if m := rePerson.FindStringSubmatch(text); m != nil {
			return m[1]
		}
	case "money":
		return reMoney.FindString(text)
	}
	return ""
}

// normalise returns "" when raw is not a value of this kind: a substitution can swap any word.
func normalise(kind, raw string) string {
	switch {
	case kind == "age":
		return number(raw)
	case kind == "money" && reMoney.FindString(raw) == raw:
		return raw
	case kind == "person" && reName.MatchString(raw):
		return raw
	}
	return ""
}

func kindOf(section string) string {
	for _, f := range []Field{age, trustee, protect, gift} {
		if f.Section == section {
			return f.Kind
		}
	}
	return ""
}

func amendmentID(t Trust, ordinal string) string {
	for _, d := range t.Docs {
		if strings.HasPrefix(d.Title, ordinal+" Amendment") {
			return d.ID
		}
	}
	return ""
}

// readAmendment recognises only operative language. Anything else yields nothing.
func readAmendment(t Trust, p Para) (Op, bool) {
	op := Op{Para: p.ID, Quote: p.Text, Kind: "set"}
	switch {
	case reRevoke.MatchString(p.Text):
		op.Kind, op.Target = "revoke", amendmentID(t, reRevoke.FindStringSubmatch(p.Text)[1])
		return op, op.Target != ""
	case reRestate.MatchString(p.Text):
		op.Kind = "restate"
	case reDelete.MatchString(p.Text):
		op.Kind = "remove"
	case reSubstitute.MatchString(p.Text):
		op.Value = normalise(kindOf(p.Section), reSubstitute.FindStringSubmatch(p.Text)[1])
	case reReplace.MatchString(p.Text):
		op.Value = stated(kindOf(p.Section), reReplace.FindStringSubmatch(p.Text)[1])
	default:
		return op, false
	}
	return op, op.Kind != "set" || op.Value != ""
}

func containsWords(text, words string) bool {
	return regexp.MustCompile(`\b` + regexp.QuoteMeta(words) + `\b`).MatchString(text)
}
