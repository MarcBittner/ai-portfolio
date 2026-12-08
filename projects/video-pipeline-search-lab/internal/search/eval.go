package search

import (
	"fmt"
	"math"

	"vidlab/internal/corpus"
)

type Row struct {
	Mode    Mode    `json:"mode"`
	MRR     float64 `json:"mrr"`
	Recall3 float64 `json:"recall_at_3"`
	Top1    float64 `json:"top1"`
	N       int     `json:"n"`
}

func round(x float64) float64 { return math.Round(x*1000) / 1000 }

func Eval() []Row {
	idx := map[string]*Index{}
	for _, t := range corpus.Tenants {
		idx[t] = Build(t)
	}
	var rows []Row
	for _, m := range Modes {
		var rr, r3, t1 float64
		for _, q := range corpus.Queries {
			for i, h := range idx[q.Tenant].Search(q.Text, m, 10) {
				if h.ID == q.Gold {
					rr += 1 / float64(i+1)
					if i < 3 {
						r3++
					}
					if i == 0 {
						t1++
					}
					break
				}
			}
		}
		n := float64(len(corpus.Queries))
		rows = append(rows, Row{m, round(rr / n), round(r3 / n), round(t1 / n), len(corpus.Queries)})
	}
	return rows
}

func Gate(rows []Row) error {
	by := map[Mode]Row{}
	for _, r := range rows {
		by[r.Mode] = r
	}
	if by[Hybrid].MRR < by[BM25].MRR || by[HybridRerank].MRR < by[Hybrid].MRR {
		return fmt.Errorf("fusion and re-ranking must not lose to the stage before them")
	}
	if by[HybridRerank].MRR < 0.70 || by[HybridRerank].Recall3 < 0.80 {
		return fmt.Errorf("hybrid+rerank regressed: %+v", by[HybridRerank])
	}
	return nil
}
