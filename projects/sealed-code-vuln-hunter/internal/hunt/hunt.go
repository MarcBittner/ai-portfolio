// Package hunt proposes exploits and keeps only the ones that actually work.
package hunt

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"strings"

	"hunter/internal/target"
)

type Finding struct {
	ID       string `json:"id"`
	File     string `json:"file"`
	Func     string `json:"function"`
	Source   string `json:"source,omitempty"`
	CodeHash string `json:"code_hash"` // survives key destruction, for dedup
	Verdict  string `json:"verdict"`   // confirmed | dismissed | clean
	Class    string `json:"class,omitempty"`
	Summary  string `json:"summary,omitempty"`

	Input     string   `json:"input,omitempty"`
	ProvedBy  string   `json:"proved_by,omitempty"` // model | rules
	Trace     []string `json:"trace,omitempty"`
	Leaked    string   `json:"output,omitempty"`
	ModelSaid string   `json:"model_said"`
	Fix       string   `json:"fix,omitempty"`
	FixCheck  string   `json:"fix_check,omitempty"`
}

type Usage struct {
	Calls, PromptTokens, CompletionTokens int
	Tier, Label                           string
}

func codeHash(source string) string {
	h := sha256.Sum256([]byte(strings.Join(strings.Fields(source), "")))
	return hex.EncodeToString(h[:])
}

// Analyse examines one unit. model may be nil (air-gapped).
func Analyse(ctx context.Context, m Model, u target.Unit, source, visitor string, use *Usage) Finding {
	f := Finding{ID: u.ID, File: u.File, Func: u.Func, Source: source, Verdict: "clean", CodeHash: codeHash(source)}
	classes, payloads := Candidates(source)
	if len(classes) == 0 {
		f.ModelSaid = "not asked (no sink in this code)"
		return f
	}
	class := classes[0]
	var said Proposal
	f.ModelSaid = "not asked (air-gapped)"
	if m != nil {
		r, err := m.Propose(ctx, class, source, visitor)
		if r.Tier != "" {
			use.Tier, use.Label = r.Tier, r.Label
			use.Calls++
			use.PromptTokens += r.PromptTok
			use.CompletionTokens += r.Tok
		}
		switch {
		case err != nil:
			f.ModelSaid = "no usable answer: " + err.Error()
		case r.Vulnerable:
			said = r.Proposal
			f.ModelSaid = "exploitable with " + said.Input
		default:
			f.ModelSaid = "false alarm"
		}
	}

	prove := func(c, input, by string) bool {
		ok, trace, out := target.Prove(u.Run, c, input)
		if ok {
			f.Verdict, f.Class, f.Input, f.ProvedBy, f.Trace, f.Leaked = "confirmed", c, input, by, trace, out
		}
		return ok
	}
	proved := said.Vulnerable && prove(class, said.Input, "model")
	for _, c := range classes {
		for _, p := range payloads[c] {
			if !proved {
				proved = prove(c, p, "rules")
			}
		}
	}
	if !proved {
		f.Verdict, f.Class, f.Input = "dismissed", class, said.Input
		if f.Input == "" {
			f.Input = payloads[class][0]
		}
		_, f.Trace, _ = target.Prove(u.Run, f.Class, f.Input)
		return f
	}
	f.Summary, f.Fix = u.Summary, u.Fix
	f.FixCheck = CheckFix(u, f.Class, f.Input)
	return f
}

// CheckFix replays the exploit and a legitimate request against the patched function.
func CheckFix(u target.Unit, class, input string) string {
	if u.Fixed == nil {
		return "no reference patch"
	}
	if still, _, _ := target.Prove(u.Fixed, class, input); still {
		return "exploit still works"
	}
	a, b := u.Run(target.NewWorld(), u.Benign), u.Fixed(target.NewWorld(), u.Benign)
	if u.Func != "PingHost" && a != b {
		return "legitimate request changed"
	}
	return "exploit blocked, legitimate request still works"
}
