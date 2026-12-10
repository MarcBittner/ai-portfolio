// Package ask turns a plain-English question into a rate filter. A model may propose it; code only accepts catalog values.
package ask

import (
	"encoding/json"
	"errors"
	"regexp"
	"strings"

	"rateexplorer/internal/rates"
)

type rule struct {
	value string
	re    *regexp.Regexp
}

func rx(p string) *regexp.Regexp { return regexp.MustCompile(`(?i)\b(?:` + p + `)\b`) }

// Order matters: inpatient wording must win over the surgeon-fee and outpatient codes.
var codeRules = []rule{
	{"470", rx(`inpatient (?:knee|hip|joint)[a-z ]*|(?:knee|hip) replacement[a-z ]*(?:inpatient|hospital stay)|drg 470`)},
	{"807", rx(`inpatient (?:delivery|birth)|(?:delivery|birth) (?:stay|inpatient)|drg 807`)},
	{"73721", rx(`knee mri|mri (?:of (?:a |the )?)?knee|73721`)},
	{"70450", rx(`head ct|ct (?:of (?:a |the )?)?(?:head|brain)|70450`)},
	{"45378", rx(`colonoscop(?:y|ies)|45378`)},
	{"80053", rx(`metabolic panel|cmp|blood ?work|80053`)},
	{"77067", rx(`mammogram|mammography|77067`)},
	{"93000", rx(`ekg|ecg|electrocardiogram|93000`)},
	{"27447", rx(`knee replacement|27447`)},
	{"59400", rx(`obstetric|childbirth|giving birth|vaginal delivery|having a baby|59400`)},
	{"99285", rx(`emergency|er visit|99285`)},
	{"99213", rx(`office visit|doctor visit|checkup|check-up|99213`)},
}

var payerRules = []rule{
	{"Alder", rx(`alder`)}, {"Beacon", rx(`beacon`)}, {"Crestline", rx(`crestline`)},
	{"Dovetail", rx(`dovetail`)}, {"Evergreen", rx(`evergreen`)}, {"Foxglove", rx(`foxglove`)},
}

var regionRules = []rule{
	{"Northeast", rx(`north ?east(?:ern)?|new england`)}, {"Midwest", rx(`mid ?west(?:ern)?`)},
	{"South", rx(`south(?:ern)?`)}, {"West", rx(`west(?:ern)?(?: coast)?`)},
}

var planRules = []rule{{"PPO", rx(`ppo`)}, {"HMO", rx(`hmo`)}, {"EPO", rx(`epo`)}}

func first(rules []rule, q string) string {
	for _, r := range rules {
		if r.re.MatchString(q) {
			return r.value
		}
	}
	return ""
}

// Keywords is the deterministic reader. It returns false when no procedure is recognised.
func Keywords(q string) (rates.Filter, bool) {
	f := rates.Filter{Code: first(codeRules, q), Payer: first(payerRules, q), Region: first(regionRules, q), Plan: first(planRules, q)}
	return f, f.Code != ""
}

// System is the instruction given to the model.
func System() string {
	var b strings.Builder
	b.WriteString("Turn the question into JSON with keys code, region, plan, payer. Use only these values, or an empty string. Reply with JSON only.\ncodes:")
	for _, c := range rates.Codes {
		b.WriteString(" " + c.Code + "=" + c.Name + ";")
	}
	b.WriteString("\nregions: " + strings.Join(rates.Regions, ", "))
	b.WriteString("\nplans: " + strings.Join(rates.Plans, ", "))
	b.WriteString("\npayers: " + strings.Join(rates.Payers, ", "))
	return b.String()
}

var objRe = regexp.MustCompile(`\{[^{}]*\}`)

// Parse accepts a model reply only if every value is in the catalog and nothing was filtered that the question did not mention.
func Parse(reply, question string) (rates.Filter, error) {
	var f rates.Filter
	if err := json.Unmarshal([]byte(objRe.FindString(reply)), &f); err != nil {
		return f, errors.New("reply is not the requested JSON")
	}
	if rates.CodeIndex(f.Code) < 0 {
		return f, errors.New("reply names a billing code that is not in the data")
	}
	k, _ := Keywords(question)
	for _, p := range []struct {
		name, got, said string
		list            []string
	}{{"region", f.Region, k.Region, rates.Regions}, {"plan", f.Plan, k.Plan, rates.Plans}, {"payer", f.Payer, k.Payer, rates.Payers}} {
		if p.got != "" && !contains(p.list, p.got) {
			return f, errors.New("reply names an unknown " + p.name)
		}
		if p.got != p.said {
			return f, errors.New("reply's " + p.name + " does not match the question")
		}
	}
	if k.Code != "" && k.Code != f.Code {
		return f, errors.New("reply's billing code does not match the question")
	}
	return f, nil
}

func contains(l []string, v string) bool {
	for _, x := range l {
		if x == v {
			return true
		}
	}
	return false
}
