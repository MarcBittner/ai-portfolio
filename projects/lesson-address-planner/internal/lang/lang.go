// Package lang tells which language a text is really in, sentence by sentence.
package lang

import (
	"strings"
	"unicode"
)

var common = map[string]string{
	"en": "the of and to in is that it for as with are this be on by from or an each when which you have not its can than into they more your then two if both we at what how there one",
	"es": "el la los las de y en que un una es se por con para su al lo como más son cada del cuando pero sin sobre entre este esta tiene si dos hay muy también donde entonces puede ambos",
	"pt": "o a os as de e em que um uma é se por com para seu ao como mais são cada do da dos das no na nos nas quando mas sem sobre entre este esta tem dois duas há muito também não pela pelo ambos sua",
	"fr": "le la les de et en que un une est se par avec pour son au aux comme plus sont chaque du des quand mais sans sur entre ce cette il elle deux dans qui ne pas ou leur ses on si peut alors vous",
	"de": "der die das und in zu den ist von mit für auf ein eine einer eines nicht sich des dem sind wird als auch es an werden aus er bei nach man wenn oder wie im zum zur jede jeder zwei durch kann",
	"it": "il lo la i gli le di e in che un una è si per con da su al come più sono ogni del della dei delle quando ma senza tra fra questo questa ha due anche dove non può nel nella",
	"nl": "de het een en van in is dat op te voor met zijn als aan er door ook om niet bij uit naar dan wordt worden elke elk twee wanneer maar over deze dit kan je hun",
}

var words = func() map[string]map[string]bool {
	out := map[string]map[string]bool{}
	for l, list := range common {
		out[l] = map[string]bool{}
		for _, w := range strings.Fields(list) {
			out[l][w] = true
		}
	}
	return out
}()

// Languages with a script of their own need no word list.
var scripts = []struct {
	lang  string
	table *unicode.RangeTable
}{{"hi", unicode.Devanagari}, {"ar", unicode.Arabic}, {"ru", unicode.Cyrillic}, {"ko", unicode.Hangul}, {"ja", unicode.Hiragana}, {"zh", unicode.Han}}

// Known says whether a text can be told to be in this language or not.
func Known(l string) bool {
	if _, ok := common[l]; ok {
		return true
	}
	for _, s := range scripts {
		if s.lang == l {
			return true
		}
	}
	return false
}

// Primary cuts a tag such as pt-BR down to pt.
func Primary(tag string) string {
	first, _, _ := strings.Cut(strings.ReplaceAll(strings.ToLower(strings.TrimSpace(tag)), "_", "-"), "-")
	return first
}

// Words splits a text the way the language check and the similarity check read it.
func Words(text string) []string {
	return strings.FieldsFunc(strings.ToLower(text), func(r rune) bool { return !unicode.IsLetter(r) && !unicode.IsMark(r) && !unicode.IsDigit(r) })
}

func sentence(text string) (string, int) {
	list := Words(text)
	letters, by := 0, map[string]int{}
	for _, r := range text {
		if !unicode.IsLetter(r) {
			continue
		}
		letters++
		for _, s := range scripts {
			if unicode.Is(s.table, r) {
				by[s.lang]++
				break
			}
		}
	}
	// Japanese mixes its own letters with Chinese ones. Chinese has none of the Japanese.
	if by["ja"] > 0 {
		by["ja"], by["zh"] = by["ja"]+by["zh"], 0
	}
	for _, s := range scripts {
		if by[s.lang]*2 > letters {
			return s.lang, max(len(list), letters/4)
		}
	}
	best, top, second := "", 0, 0
	for l, set := range words {
		n := 0
		for _, w := range list {
			if set[w] {
				n++
			}
		}
		if n > top {
			best, top, second = l, n, top
		} else if n > second {
			second = n
		}
	}
	if top == second {
		return "", len(list)
	}
	return best, len(list)
}

// Shares gives the share of the words that stand in sentences of each language.
// Sentences that could be either, such as a formula, are left out.
func Shares(text string) map[string]float64 {
	total, by := 0, map[string]int{}
	for _, part := range strings.FieldsFunc(text, func(r rune) bool { return strings.ContainsRune(".!?。।\n", r) }) {
		if l, n := sentence(part); l != "" {
			by[l] += n
			total += n
		}
	}
	out := map[string]float64{}
	for l, n := range by {
		out[l] = float64(n) / float64(total)
	}
	return out
}
