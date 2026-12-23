package main

import (
	"errors"
	"strings"
)

const (
	brandName    = "Harbor Credit Union"
	brandToken   = "harborcu"
	confirmScore = 70
	reviewScore  = 40
)

var official = map[string]bool{"harborcu.com": true, "@harborcu": true}

var confusables = strings.NewReplacer(
	"а", "a", "е", "e", "о", "o", "р", "p", "с", "c", "і", "i",
	"0", "o", "1", "l", "rn", "m",
)

type Signal struct {
	Text   string `json:"text"`
	Points int    `json:"points"`
}

// canonical is the key one threat keeps however a source spells it.
func canonical(kind, target string) (string, error) {
	t := strings.TrimSuffix(strings.ToLower(strings.TrimSpace(target)), ".")
	switch {
	case t == "":
		return "", errors.New("empty target")
	case kind == "domain" && (strings.ContainsAny(t, " /@") || !strings.Contains(t, ".")):
		return "", errors.New("not a domain name")
	case kind == "account" && !strings.HasPrefix(t, "@"):
		return "", errors.New("account handle must start with @")
	}
	return t, nil
}

func isOfficial(key string) bool {
	if official[key] {
		return true
	}
	for o := range official {
		if strings.Contains(o, ".") && strings.HasSuffix(key, "."+o) {
			return true
		}
	}
	return false
}

func squash(s string) string {
	return strings.Map(func(r rune) rune {
		if r == '-' || r == '_' || r == '.' || r == ' ' || r == '@' {
			return -1
		}
		return r
	}, s)
}

// distance is edit distance counting a swap of neighbouring letters as one edit.
func distance(a, b string) int {
	x, y := []rune(a), []rune(b)
	d := make([][]int, len(x)+1)
	for i := range d {
		d[i] = make([]int, len(y)+1)
		d[i][0] = i
	}
	for j := range d[0] {
		d[0][j] = j
	}
	for i := 1; i <= len(x); i++ {
		for j := 1; j <= len(y); j++ {
			cost := 1
			if x[i-1] == y[j-1] {
				cost = 0
			}
			d[i][j] = min(d[i-1][j]+1, d[i][j-1]+1, d[i-1][j-1]+cost)
			if i > 1 && j > 1 && x[i-1] == y[j-2] && x[i-2] == y[j-1] {
				d[i][j] = min(d[i][j], d[i-2][j-2]+1)
			}
		}
	}
	return d[len(x)][len(y)]
}

func nameSignal(key string) (Signal, bool) {
	flat := squash(key)
	folded := confusables.Replace(flat)
	switch {
	case folded != flat && strings.Contains(folded, brandToken):
		return Signal{"Brand name spelled with look-alike characters", 45}, true
	case strings.Contains(flat, brandToken):
		return Signal{"Contains the brand name", 35}, true
	}
	label := key
	if i := strings.LastIndex(key, "."); i > 0 {
		label = key[:i]
	}
	if distance(squash(label), brandToken) <= 1 {
		return Signal{"One typo away from the brand name", 40}, true
	}
	return Signal{}, false
}

var featureSignals = []struct {
	id string
	Signal
}{
	{"password_form", Signal{"Asks visitors for a password", 30}},
	{"asks_for_payment", Signal{"Asks people to send money", 30}},
	{"copied_logo", Signal{"Uses a copy of the logo", 20}},
	{"mail_records", Signal{"Set up to send email", 10}},
}

// score is rules only, so every point an analyst sees has a stated reason.
func score(key string, ageDays int, features map[string]bool) (int, []Signal) {
	name, ok := nameSignal(key)
	if !ok || isOfficial(key) {
		return 0, nil
	}
	signals := []Signal{name}
	for _, f := range featureSignals {
		if features[f.id] {
			signals = append(signals, f.Signal)
		}
	}
	if ageDays <= 7 {
		signals = append(signals, Signal{"Created in the last 7 days", 10})
	}
	total := 0
	for _, s := range signals {
		total += s.Points
	}
	return min(total, 100), signals
}
