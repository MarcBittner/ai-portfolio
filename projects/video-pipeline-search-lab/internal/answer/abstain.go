package answer

import (
	"vidlab/internal/corpus"
	"vidlab/internal/search"
)

// OutOfScope are questions no segment of the named tenant answers: other-tenant topics and unrelated ones.
var OutOfScope = []corpus.Query{
	{Tenant: "clinic", Text: "how do I check the forklift tires"},
	{Tenant: "clinic", Text: "stop the truck rolling away from the dock"},
	{Tenant: "warehouse", Text: "can I chew gum before surgery"},
	{Tenant: "warehouse", Text: "what is the refund policy for shoes"},
	{Tenant: "clinic", Text: "who won the world cup"},
	{Tenant: "warehouse", Text: "what is the capital of france"},
	{Tenant: "clinic", Text: "how do I reset my password"},
	{Tenant: "warehouse", Text: "how do I bake sourdough bread"},
}

type AbstainStats struct {
	FalseAbstain, InScope, CorrectAbstain, OutOfScope int
}

func Abstention() AbstainStats {
	idx := map[string]*search.Index{}
	for _, t := range corpus.Tenants {
		idx[t] = search.Build(t)
	}
	st := AbstainStats{InScope: len(corpus.Queries), OutOfScope: len(OutOfScope)}
	for _, q := range corpus.Queries {
		if weak(idx[q.Tenant], q.Text) {
			st.FalseAbstain++
		}
	}
	for _, q := range OutOfScope {
		if weak(idx[q.Tenant], q.Text) {
			st.CorrectAbstain++
		}
	}
	return st
}
