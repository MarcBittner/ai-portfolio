package lang

import "testing"

func TestShares(t *testing.T) {
	en := "To add two fractions, both must have the same denominator. "
	pt := "Para somar duas frações, as duas precisam ter o mesmo denominador. "
	for _, c := range []struct {
		name, text, lang string
		low, high        float64
	}{
		{"english", en, "en", 1, 1},
		{"portuguese, not spanish", pt, "pt", 1, 1},
		{"spanish, not portuguese", "Para sumar dos fracciones, las dos deben tener el mismo denominador.", "es", 1, 1},
		{"half and half", en + pt, "pt", 0.45, 0.6},
		{"a formula says nothing", pt + "1/2 + 1/3 = 5/6. ", "pt", 1, 1},
		{"hindi by its script", "भिन्नों को जोड़ने के लिए हर समान होना चाहिए।", "hi", 1, 1},
		{"japanese with many chinese characters", "二つの分数の分母が同一の場合、分子同士を加算する。", "ja", 1, 1},
		{"chinese", "两个分数的分母相同时，把分子相加。", "zh", 1, 1},
		{"empty", "", "en", 0, 0},
	} {
		if got := Shares(c.text)[c.lang]; got < c.low || got > c.high {
			t.Errorf("%s: %s share %.2f, want %.2f to %.2f", c.name, c.lang, got, c.low, c.high)
		}
	}
}

func TestPrimary(t *testing.T) {
	for in, want := range map[string]string{"pt-BR": "pt", "EN_us": "en", " es ": "es"} {
		if got := Primary(in); got != want {
			t.Errorf("Primary(%q) = %q, want %q", in, got, want)
		}
	}
}
