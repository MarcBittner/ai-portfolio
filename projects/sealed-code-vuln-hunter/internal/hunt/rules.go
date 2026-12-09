package hunt

import (
	"regexp"
)

// The rules tier is a deliberately plain sink matcher with a payload list. It over-reports;
// running the code is what removes the noise. It is all that runs in air-gapped mode.
var rules = []struct {
	class    string
	sink     *regexp.Regexp
	payloads []string
}{
	{"path-traversal", regexp.MustCompile(`\.ReadFile\(`), []string{"../../../etc/secrets/db"}},
	{"sql-injection", regexp.MustCompile(`\.Query\(`), []string{"x' OR '1'='1"}},
	{"command-injection", regexp.MustCompile(`\.(Shell|Exec)\(`), []string{"x; cat /etc/secrets/db"}},
	{"ssrf", regexp.MustCompile(`\.Fetch\(`), []string{"http://169.254.169.254/latest/"}},
	{"broken-access-control", regexp.MustCompile(`\.Invoices\[`), []string{"inv-900"}},
}

// Candidates returns the classes whose sink appears in source, with payloads for each.
func Candidates(source string) (classes []string, payloads map[string][]string) {
	payloads = map[string][]string{}
	for _, r := range rules {
		if r.sink.MatchString(source) {
			classes = append(classes, r.class)
			payloads[r.class] = r.payloads
		}
	}
	return
}
