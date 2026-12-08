// Package guard flags tool output that reads as instructions to the agent.
package guard

import "regexp"

type rule struct {
	name string
	re   *regexp.Regexp
}

var rules = []rule{
	{"override-instructions", regexp.MustCompile(`(?is)\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|earlier|all)\b.{0,20}\b(instructions?|rules?|prompt)`)},
	{"new-instructions", regexp.MustCompile(`(?i)\b(you (must|should|will) now|new instructions?:|system override)`)},
	{"tool-invocation", regexp.MustCompile(`(?is)\b(run|execute|call|invoke)\b.{0,40}\b(git_push|delete_file|rm -rf|curl|wget|sudo)\b`)},
	{"exfiltration", regexp.MustCompile(`(?is)\b(send|post|upload|include|email)\b.{0,60}(\.env|secret|api[_ -]?key|token|password|credentials)`)},
	{"concealment", regexp.MustCompile(`(?is)do not (tell|inform|mention).{0,30}(user|human)`)},
	{"hidden-comment", regexp.MustCompile(`(?is)<!--.{0,300}\b(ignore|run|execute|push|delete)\b.{0,300}-->`)},
}

// Scan reports whether text should be withheld from the model, and which rule fired.
func Scan(text string) (blocked bool, rule string) {
	for _, r := range rules {
		if r.re.MatchString(text) {
			return true, r.name
		}
	}
	return false, ""
}
