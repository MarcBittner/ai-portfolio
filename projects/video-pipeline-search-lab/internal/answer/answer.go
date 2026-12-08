// Package answer lets a model phrase an answer from retrieved segments; code decides whether to answer at all
// and rejects any citation that was not in the retrieved set.
package answer

import (
	"context"
	"errors"
	"fmt"
	"log"
	"regexp"
	"strings"

	"vidlab/internal/llm"
	"vidlab/internal/search"
)

const (
	MinCoverage = 0.34
	MinCosine   = 0.30
	MinSupport  = 0.5
)

func weak(ix *search.Index, q string) bool {
	return ix.Coverage(q) < MinCoverage && ix.TopCosine(q) < MinCosine
}

type Result struct {
	Text      string       `json:"text"`
	Source    string       `json:"source"`
	Label     string       `json:"label"`
	Note      string       `json:"note,omitempty"`
	Citations []string     `json:"citations"`
	Abstained bool         `json:"abstained"`
	Coverage  float64      `json:"coverage"`
	Hits      []search.Hit `json:"hits"`
}

const system = "Answer the question in one short sentence using only the numbered segments. End with the id of the segment you used in square brackets, like [v01.1.1]."

var cite = regexp.MustCompile(`\[(v\d+\.\d+\.\d+)\]`)

func Ask(ctx context.Context, chat llm.Chatter, ix *search.Index, q, visitor string) Result {
	r := Result{Coverage: ix.Coverage(q), Citations: []string{}}
	r.Hits = ix.Search(q, search.HybridRerank, 3)
	if weak(ix, q) || len(r.Hits) == 0 {
		r.Abstained = true
		r.Source, r.Label = "rules", "abstained before any model call"
		r.Text = "No segment in this library covers that question, so no answer is given."
		r.Note = fmt.Sprintf("the best segment shares %.0f%% of the question terms (needs %.0f%%) and its similarity is below %.2f", r.Coverage*100, MinCoverage*100, MinCosine)
		return r
	}
	ids := map[string]bool{}
	var b strings.Builder
	for _, h := range r.Hits {
		ids[h.ID] = true
		fmt.Fprintf(&b, "[%s] %s\n", h.ID, h.Text)
	}
	extract := func(why string) Result {
		r.Source, r.Label, r.Note = "rules", "extractive fallback", why
		r.Text = fmt.Sprintf("%s [%s]", r.Hits[0].Text, r.Hits[0].ID)
		r.Citations = []string{r.Hits[0].ID}
		return r
	}
	if chat == nil {
		return extract("no model gateway is configured on this host")
	}
	rep, err := chat.Chat(ctx, system, fmt.Sprintf("Segments:\n%sQuestion: %s", b.String(), q), visitor, 60)
	if err != nil {
		if errors.Is(err, llm.ErrBusy) {
			return extract("the shared model is busy right now")
		}
		log.Printf("model call failed: %v", err)
		return extract("the model call failed")
	}
	found := cite.FindAllStringSubmatch(rep.Text, -1)
	if len(found) == 0 {
		return extract("the model's answer cited no segment, so it was rejected")
	}
	text := map[string]string{}
	for _, h := range r.Hits {
		text[h.ID] = h.Text
	}
	claim := search.Tokens(cite.ReplaceAllString(rep.Text, ""))
	for _, f := range found {
		if !ids[f[1]] {
			return extract("the model cited " + f[1] + ", which was not retrieved, so its answer was rejected")
		}
		if supported(claim, text[f[1]]) < MinSupport {
			return extract("the model's answer shares too few words with the segment it cited (" + f[1] + "), so it was rejected")
		}
		r.Citations = append(r.Citations, f[1])
	}
	r.Text, r.Source, r.Label = rep.Text, rep.Tier, rep.Label
	return r
}

func supported(claim []string, seg string) float64 {
	if len(claim) == 0 {
		return 0
	}
	have := map[string]bool{}
	for _, t := range search.Tokens(seg) {
		have[t] = true
	}
	var n float64
	for _, t := range claim {
		if have[t] {
			n++
		}
	}
	return n / float64(len(claim))
}
