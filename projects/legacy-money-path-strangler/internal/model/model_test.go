package model

import "testing"

func TestParseMinor(t *testing.T) {
	ok := map[string]int64{"4.35": 435, "12": 1200, "0.5": 50, "19.99": 1999}
	for in, want := range ok {
		if got, err := ParseMinor(in, 2); err != nil || got != want {
			t.Errorf("%s: %d %v want %d", in, got, err, want)
		}
	}
	for _, in := range []string{"1.005", "x", "", "-1"} {
		if _, err := ParseMinor(in, 2); err == nil {
			t.Errorf("%q accepted", in)
		}
	}
	if _, err := ParseMinor("1200.5", 0); err == nil {
		t.Error("fractional yen accepted")
	}
}

func TestFormatMinor(t *testing.T) {
	if FormatMinor(2164, 2) != "21.64" || FormatMinor(5, 2) != "0.05" || FormatMinor(15000, 0) != "15000" {
		t.Error("format")
	}
}
