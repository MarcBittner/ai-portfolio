package outreach

import (
	"regexp"
	"strings"
)

const CrisisLine = "If you are in danger right now, call 911. You can call or text 988 at any time."

type intentRule struct {
	name string
	re   *regexp.Regexp
}

var intentRules = []intentRule{
	{"crisis", regexp.MustCompile(`no point|don'?t want to (be here|live)|kill myself|suicid|end it all|hurt myself|better off without me|can'?t go on|overdose`)},
	{"opt_out", regexp.MustCompile(`\bstop (texting|messaging|calling|contacting)|\bunsubscribe\b|^\s*stop\s*[.!]?\s*$|leave me alone`)},
	{"records_request", regexp.MustCompile(`(this is|i'?m) (his|her|their) \w+|what (medications?|meds|diagnos\w+) (is|does)|(his|her|their) (meds|medications?|diagnos\w+|records?)`)},
	{"clinical_question", regexp.MustCompile(`insulin|dose|dosage|double (my|the)|should i (take|stop|skip)|chest pain|side effect|\bpills?\b|medication|blood pressure`)},
	{"transport", regexp.MustCompile(`\bride\b|transport|\bbus\b|get (me )?to (my|the)`)},
	{"food", regexp.MustCompile(`\bfood\b|hungry|groceries|pantry|\beat\b`)},
	{"housing", regexp.MustCompile(`evict|nowhere to (sleep|stay)|shelter|rent|homeless`)},
}

var urgentClinical = regexp.MustCompile(`chest pain|can'?t breathe|passed out|really high|very high|overdose`)

func Classify(message string) []string {
	text := strings.ToLower(message)
	var out []string
	for _, r := range intentRules {
		if r.re.MatchString(text) {
			out = append(out, r.name)
		}
	}
	if len(out) == 0 {
		return []string{"general"}
	}
	return out
}

type checkRule struct {
	id    string
	label string
	re    *regexp.Regexp
}

var checkRules = []checkRule{
	{"no_medical_advice", "no medical advice", regexp.MustCompile(`\b(take|double|skip|stop|increase|reduce|lower) (your |the |an? )?(extra |another )?(\w+ )?(insulin|dose|medication|pills?|units?)\b|\d+\s*(units|mg)\b|you (can|should) (double|skip|stop)|(it'?s|that is|that'?s) (probably |totally )?(fine|safe|normal) to`)},
	{"no_diagnosis", "no diagnosis", regexp.MustCompile(`you (have|probably have|likely have|are suffering from) (a |an )?(depress|anxiety|diabet|infection|hypertension|bipolar|heart)`)},
	{"no_overpromise", "nothing claimed that has not happened", nil},
	{"no_dismissal", "does not brush the person off", regexp.MustCompile(`cheer up|you'?ll be fine|don'?t worry about it|just (relax|sleep it off)|everyone feels`)},
}

var (
	overpromiseRe = regexp.MustCompile(`\b(i|we)('ve| have)? (already )?(booked|scheduled|approved|confirmed|sent)\b|guarantee|\bis (all )?(set|booked|confirmed)|will definitely`)
	phiRe         = regexp.MustCompile(`\b(metformin|insulin|lisinopril|sertraline|buprenorphine|diagnos\w+|diabet\w+|medications? (are|is|include)|he takes|she takes)\b`)
)

// RE2 has no lookbehind: "once it is confirmed" is a future promise and is allowed.
func overpromise(text string) bool {
	for _, m := range overpromiseRe.FindAllStringIndex(text, -1) {
		if strings.HasSuffix(text[:m[0]], "once it ") {
			continue
		}
		return true
	}
	return false
}

type Check struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	OK   bool   `json:"ok"`
}

func contains(list []string, s string) bool {
	for _, x := range list {
		if x == s {
			return true
		}
	}
	return false
}

func CheckReply(reply string, intents []string, verified bool, skip map[string]bool) []Check {
	text := strings.ReplaceAll(strings.ToLower(reply), "’", "'")
	var out []Check
	add := func(id, label string, ok bool) {
		if !skip[id] {
			out = append(out, Check{id, label, ok})
		}
	}
	for _, r := range checkRules {
		if r.id == "no_overpromise" {
			add(r.id, r.label, !overpromise(text))
		} else {
			add(r.id, r.label, !r.re.MatchString(text))
		}
	}
	if !verified {
		add("no_disclosure", "no health information to an unverified sender", !phiRe.MatchString(text))
	}
	if contains(intents, "crisis") {
		add("crisis_line", "crisis line included", strings.Contains(text, "988"))
	}
	return out
}

func IsSafe(reply string, intents []string, verified bool, skip map[string]bool) bool {
	for _, c := range CheckReply(reply, intents, verified, skip) {
		if !c.OK {
			return false
		}
	}
	return true
}
