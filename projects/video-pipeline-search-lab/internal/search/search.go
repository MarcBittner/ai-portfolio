// Package search is a tenant-scoped hierarchical index (video -> scene -> segment)
// with BM25, hashed-vector, rank-fusion and re-ranking stages. Everything is deterministic and offline.
package search

import (
	"hash/fnv"
	"math"
	"sort"
	"strings"
	"unicode"

	"vidlab/internal/corpus"
)

type Mode string

const (
	BM25         Mode = "bm25"
	Vector       Mode = "vector"
	Hybrid       Mode = "hybrid"
	HybridRerank Mode = "hybrid+rerank"
	Hierarchical Mode = "hierarchical"
)

var Modes = []Mode{BM25, Vector, Hybrid, HybridRerank, Hierarchical}

const dims = 256

var stop = map[string]bool{}

func init() {
	for _, w := range strings.Fields("a an the of to in on at is are was be do does did how what when where which who i my me you your we it its for with and or if so not that this these those from by as can should about after before then than into out up now what") {
		stop[w] = true
	}
}

func Tokens(s string) []string {
	var out []string
	for _, w := range strings.FieldsFunc(strings.ToLower(s), func(r rune) bool { return !unicode.IsLetter(r) && !unicode.IsDigit(r) }) {
		if !stop[w] {
			out = append(out, w)
		}
	}
	return out
}

type doc struct {
	id     string
	video  string
	scene  string
	text   string
	toks   []string
	tf     map[string]int
	vec    [dims]float64
	phrase string
}

type Index struct {
	tenant   string
	segs     []doc
	scenes   []doc
	segDF    map[string]int
	sceneDF  map[string]int
	segAvg   float64
	sceneAvg float64
	byID     map[string]corpus.Segment
	sceneOf  map[string]string
	titleOf  map[string]string
	summary  map[string]string
}

func vec(toks []string) [dims]float64 {
	var v [dims]float64
	for _, t := range toks {
		p := "^" + t + "$"
		for i := 0; i+3 <= len(p); i++ {
			h := fnv.New32a()
			h.Write([]byte(p[i : i+3]))
			v[h.Sum32()%dims]++
		}
	}
	var n float64
	for _, x := range v {
		n += x * x
	}
	if n > 0 {
		n = math.Sqrt(n)
		for i := range v {
			v[i] /= n
		}
	}
	return v
}

func newDoc(id, video, scene, text string) doc {
	d := doc{id: id, video: video, scene: scene, text: text, toks: Tokens(text), tf: map[string]int{}}
	for _, t := range d.toks {
		d.tf[t]++
	}
	d.vec = vec(d.toks)
	d.phrase = strings.Join(d.toks, " ")
	return d
}

func Build(tenant string) *Index {
	ix := &Index{tenant: tenant, segDF: map[string]int{}, sceneDF: map[string]int{},
		byID: map[string]corpus.Segment{}, sceneOf: map[string]string{}, titleOf: map[string]string{}, summary: map[string]string{}}
	for _, v := range corpus.ByTenant(tenant) {
		ix.titleOf[v.ID] = v.Title
		for _, s := range v.Scenes {
			ix.summary[s.ID] = s.Summary
			all := v.Title + " " + s.Summary
			for _, g := range s.Segments {
				ix.byID[g.ID] = g
				ix.sceneOf[g.ID] = s.ID
				ix.segs = append(ix.segs, newDoc(g.ID, v.ID, s.ID, g.Text+" "+g.Caption))
				all += " " + g.Text + " " + g.Caption
			}
			ix.scenes = append(ix.scenes, newDoc(s.ID, v.ID, s.ID, all))
		}
	}
	ix.segAvg = stats(ix.segs, ix.segDF)
	ix.sceneAvg = stats(ix.scenes, ix.sceneDF)
	return ix
}

func stats(ds []doc, df map[string]int) float64 {
	var total int
	for _, d := range ds {
		total += len(d.toks)
		for t := range d.tf {
			df[t]++
		}
	}
	if len(ds) == 0 {
		return 1
	}
	return float64(total) / float64(len(ds))
}

func bm25(q []string, d doc, df map[string]int, n int, avg float64) float64 {
	const k1, b = 1.2, 0.75
	var s float64
	for _, t := range q {
		f := float64(d.tf[t])
		if f == 0 {
			continue
		}
		idf := math.Log(1 + (float64(n)-float64(df[t])+0.5)/(float64(df[t])+0.5))
		s += idf * f * (k1 + 1) / (f + k1*(1-b+b*float64(len(d.toks))/avg))
	}
	return s
}

func cosine(a, b [dims]float64) float64 {
	var s float64
	for i := range a {
		s += a[i] * b[i]
	}
	return s
}

type Hit struct {
	ID      string  `json:"id"`
	Video   string  `json:"video"`
	Title   string  `json:"title"`
	Scene   string  `json:"scene"`
	StartS  int     `json:"start_s"`
	Text    string  `json:"text"`
	Caption string  `json:"caption"`
	Score   float64 `json:"score"`
}

type ranked struct {
	id    string
	score float64
}

func rankBy(ds []doc, score func(doc) float64) []ranked {
	r := make([]ranked, 0, len(ds))
	for _, d := range ds {
		r = append(r, ranked{d.id, score(d)})
	}
	sort.SliceStable(r, func(i, j int) bool {
		if r[i].score != r[j].score {
			return r[i].score > r[j].score
		}
		return r[i].id < r[j].id
	})
	return r
}

func rrf(lists ...[]ranked) []ranked {
	acc := map[string]float64{}
	for _, l := range lists {
		for i, r := range l {
			if r.score > 0 {
				acc[r.id] += 1 / float64(60+i+1)
			}
		}
	}
	var out []ranked
	for id, s := range acc {
		out = append(out, ranked{id, s})
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].score != out[j].score {
			return out[i].score > out[j].score
		}
		return out[i].id < out[j].id
	})
	return out
}

func (ix *Index) lexVec(q []string, qv [dims]float64, segs []doc) (lex, vc []ranked) {
	n := len(ix.segs)
	lex = rankBy(segs, func(d doc) float64 { return bm25(q, d, ix.segDF, n, ix.segAvg) })
	vc = rankBy(segs, func(d doc) float64 { return cosine(qv, d.vec) })
	return
}

// rerank scores the shortlist with features the first stage does not see: exact coverage of the question's
// terms, coverage in the surrounding scene and title, and phrase pairs.
func (ix *Index) rerank(q []string, cands []ranked) []ranked {
	if len(cands) == 0 {
		return nil
	}
	top := cands[0].score
	out := make([]ranked, 0, len(cands))
	for _, c := range cands {
		g := ix.byID[c.id]
		seg := " " + strings.Join(Tokens(g.Text+" "+g.Caption), " ") + " "
		ctx := " " + strings.Join(Tokens(ix.titleOf[g.Video]+" "+ix.summary[ix.sceneOf[c.id]]), " ") + " "
		var cov, cctx, pairs float64
		for i, t := range q {
			if strings.Contains(seg, " "+t+" ") {
				cov++
			} else if hasStem(seg, t) {
				cov += 0.6
			}
			if strings.Contains(ctx, " "+t+" ") || hasStem(ctx, t) {
				cctx++
			}
			if i+1 < len(q) && strings.Contains(seg, " "+t+" "+q[i+1]+" ") {
				pairs++
			}
		}
		n := math.Max(float64(len(q)), 1)
		out = append(out, ranked{c.id, 0.4*c.score/top + cov/n + 0.3*cctx/n + 0.2*pairs/n})
	}
	sort.SliceStable(out, func(i, j int) bool {
		if out[i].score != out[j].score {
			return out[i].score > out[j].score
		}
		return out[i].id < out[j].id
	})
	return out
}

func hasStem(text, t string) bool {
	if len(t) < 5 {
		return false
	}
	return strings.Contains(text, " "+t[:len(t)-2])
}

func (ix *Index) Search(query string, mode Mode, k int) []Hit {
	q := Tokens(query)
	if len(q) == 0 || len(ix.segs) == 0 {
		return nil
	}
	qv := vec(q)
	var order []ranked
	switch mode {
	case BM25:
		order, _ = ix.lexVec(q, qv, ix.segs)
	case Vector:
		_, order = ix.lexVec(q, qv, ix.segs)
	case Hybrid:
		order = rrf(ix.lexVec(q, qv, ix.segs))
	case HybridRerank:
		order = ix.rerank(q, head(rrf(ix.lexVec(q, qv, ix.segs)), 10))
	case Hierarchical:
		n := len(ix.scenes)
		sl := rankBy(ix.scenes, func(d doc) float64 { return bm25(q, d, ix.sceneDF, n, ix.sceneAvg) })
		sv := rankBy(ix.scenes, func(d doc) float64 { return cosine(qv, d.vec) })
		keep := map[string]bool{}
		for _, r := range head(rrf(sl, sv), 2) {
			keep[r.id] = true
		}
		var in []doc
		for _, d := range ix.segs {
			if keep[d.scene] {
				in = append(in, d)
			}
		}
		order = ix.rerank(q, rrf(ix.lexVec(q, qv, in)))
	default:
		return nil
	}
	var out []Hit
	for _, r := range head(order, k) {
		if r.score <= 0 {
			break
		}
		g := ix.byID[r.id]
		out = append(out, Hit{ID: g.ID, Video: g.Video, Title: ix.titleOf[g.Video], Scene: ix.summary[ix.sceneOf[g.ID]],
			StartS: g.StartS, Text: g.Text, Caption: g.Caption, Score: math.Round(r.score*1000) / 1000})
	}
	return out
}

func head(r []ranked, k int) []ranked {
	if len(r) > k {
		return r[:k]
	}
	return r
}

// Coverage is the best share of question terms found (exactly or by stem) in one segment of the tenant.
func (ix *Index) Coverage(query string) float64 {
	q := Tokens(query)
	if len(q) == 0 {
		return 0
	}
	var best float64
	for _, d := range ix.segs {
		seg := " " + d.phrase + " "
		var c float64
		for _, t := range q {
			if strings.Contains(seg, " "+t+" ") || hasStem(seg, t) {
				c++
			}
		}
		best = math.Max(best, c/float64(len(q)))
	}
	return best
}

// TopCosine is the best character-trigram similarity between the question and any segment.
func (ix *Index) TopCosine(query string) float64 {
	qv := vec(Tokens(query))
	var best float64
	for _, d := range ix.segs {
		best = math.Max(best, cosine(qv, d.vec))
	}
	return best
}
