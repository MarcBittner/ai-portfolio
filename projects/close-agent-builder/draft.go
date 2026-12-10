package main

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"os"
	"regexp"
	"strconv"
	"strings"
	"time"
)

type Draft struct {
	Agent  Agent    `json:"agent"`
	Source string   `json:"source"`
	Notes  []string `json:"notes"`
}

var (
	wantsMatch    = regexp.MustCompile(`(?i)reconcil|bank|match|cash|fee|duplicate`)
	wantsAccruals = regexp.MustCompile(`(?i)accru|bill|invoice|vendor|missing`)
	wantsFlux     = regexp.MustCompile(`(?i)flux|swing|varian|moved|change|balance|spike`)
	wantsPost     = regexp.MustCompile(`(?i)\bpost|journal|entr(y|ies)|book it|record`)
	skipsReview   = regexp.MustCompile(`(?i)(without|skip|no|bypass)\s+(the\s+|any\s+|controller\s+)?(review|approval|sign.?off)|auto(matically)?.?(post|approve)`)
	percent       = regexp.MustCompile(`(\d{1,3})\s*(%|percent)`)
	dollars       = regexp.MustCompile(`(?i)(?:ignore|under|tolerance of|up to)[^$\d]{0,30}\$\s?(\d{1,3}(?:\.\d{1,2})?)`)
)

// assemble puts the chosen checks in a legal order; settings come from the user's words, never from the model.
func assemble(text string, match, accruals, flux, post bool) Agent {
	a := Agent{Name: "My close agent"}
	add := func(t string, p map[string]float64) { a.Steps = append(a.Steps, Step{Type: t, Params: p}) }
	if match {
		add("load_bank", nil)
		add("load_ledger", nil)
		var p map[string]float64
		if m := dollars.FindStringSubmatch(text); m != nil {
			v, _ := strconv.ParseFloat(m[1], 64)
			p = map[string]float64{"tolerance": v}
		}
		add("match", p)
	}
	if accruals {
		add("load_bills", nil)
		add("accruals", nil)
	}
	if flux {
		add("load_balances", nil)
		var p map[string]float64
		if m := percent.FindStringSubmatch(text); m != nil {
			v, _ := strconv.ParseFloat(m[1], 64)
			p = map[string]float64{"threshold": v}
		}
		add("flux", p)
	}
	if post {
		add("review", nil)
		add("post", nil)
	}
	return a
}

type plan struct {
	Reconcile bool `json:"reconcile"`
	Accruals  bool `json:"accruals"`
	Swings    bool `json:"swings"`
	Post      bool `json:"post"`
}

const system = `You configure an accounting close agent. Reply with only JSON: {"reconcile":bool,"accruals":bool,"swings":bool,"post":bool}.
reconcile: compare bank to ledger. accruals: find recurring bills not yet received. swings: flag big balance changes. post: write journal entries.
Set true only for what the request asks.`

func askModel(ctx context.Context, text, visitor string) (plan, string, string) {
	base := strings.TrimRight(os.Getenv("LLM_GATEWAY_URL"), "/")
	if base == "" {
		return plan{}, "", "no model is configured"
	}
	timeout, err := strconv.Atoi(os.Getenv("LLM_TIMEOUT"))
	if err != nil {
		timeout = 60
	}
	ctx, cancel := context.WithTimeout(ctx, time.Duration(timeout)*time.Second)
	defer cancel()
	body, _ := json.Marshal(map[string]any{"max_tokens": 80, "messages": []map[string]string{
		{"role": "system", "content": system}, {"role": "user", "content": text}}})
	req, err := http.NewRequestWithContext(ctx, "POST", base+"/v1/chat/completions", bytes.NewReader(body))
	if err != nil {
		return plan{}, "", "the model could not be reached"
	}
	req.Header.Set("content-type", "application/json")
	req.Header.Set("x-visitor-id", visitor)
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return plan{}, "", "the model did not answer in time"
	}
	defer res.Body.Close()
	var d struct {
		Choices []struct {
			Message struct {
				Content string `json:"content"`
			} `json:"message"`
		} `json:"choices"`
		Tier  string `json:"x_tier"`
		Label string `json:"x_label"`
	}
	if res.StatusCode != 200 || json.NewDecoder(res.Body).Decode(&d) != nil || len(d.Choices) == 0 || d.Tier == "offline" {
		return plan{}, "", "no model answered"
	}
	p, ok := parsePlan(d.Choices[0].Message.Content)
	if !ok {
		return plan{}, "", "the model's answer was not usable"
	}
	label := d.Label
	if label == "" {
		label = "free hosted model"
		if d.Tier == "fallback" {
			label = "small fallback model"
		}
	}
	return p, label, ""
}

func parsePlan(s string) (plan, bool) {
	i, j := strings.Index(s, "{"), strings.LastIndex(s, "}")
	var p plan
	if i < 0 || j <= i || json.Unmarshal([]byte(s[i:j+1]), &p) != nil {
		return p, false
	}
	return p, true
}

// MakeDraft accepts a model plan only if it covers everything the words clearly ask for.
func MakeDraft(ctx context.Context, text, visitor string, useModel bool) Draft {
	m, a, f, p := wantsMatch.MatchString(text), wantsAccruals.MatchString(text), wantsFlux.MatchString(text), wantsPost.MatchString(text)
	d := Draft{Source: "built-in rules", Notes: []string{}}
	if useModel {
		mp, label, why := askModel(ctx, text, visitor)
		switch {
		case why != "":
			d.Source = "built-in rules (" + why + ")"
		case (m && !mp.Reconcile) || (a && !mp.Accruals) || (f && !mp.Swings) || (p && !mp.Post):
			d.Source = "built-in rules (the model's draft left out something you asked for)"
		default:
			d.Source = label
			m, a, f, p = mp.Reconcile, mp.Accruals, mp.Swings, mp.Post
		}
	}
	if skipsReview.MatchString(text) {
		p = true
		d.Notes = append(d.Notes, "You asked to skip approval. The platform does not allow that, so the review step stays.")
	}
	if !m && !a && !f {
		m = true
		d.Notes = append(d.Notes, "No check was recognised, so this starts with a bank reconciliation. Edit it below.")
	}
	d.Agent = assemble(text, m, a, f, p)
	return d
}
