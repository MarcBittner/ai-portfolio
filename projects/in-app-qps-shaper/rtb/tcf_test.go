package rtb

import "testing"

// 2 in base64url is 'C' then the bits below, packed by hand: version 2, 134 bits of dates, CMP,
// screen, language, list and policy versions as zero, service specific and texts 0, no special
// features, purposes 1 and 2 of 24, no legitimate interest, no purpose-one treatment, publisher
// country zero, max vendor 3, bitfield 101.
func handString() string {
	bits := "000010"                 // version
	bits += zeros(36 + 36)           // created, updated
	bits += zeros(12 + 12 + 6 + 12)  // cmp, cmp version, screen, language
	bits += zeros(12 + 6 + 1 + 1)    // list, policy, service specific, texts
	bits += zeros(12)                // special features
	bits += "11" + zeros(22)         // purposes consent
	bits += zeros(24)                // purposes legitimate interest
	bits += "0" + zeros(12)          // purpose one, country
	bits += "0000000000000011" + "0" // max vendor 3, bitfield
	bits += "101"
	const abc = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
	for len(bits)%6 != 0 {
		bits += "0"
	}
	out := ""
	for i := 0; i < len(bits); i += 6 {
		n := 0
		for _, c := range bits[i : i+6] {
			n = n*2 + int(c-'0')
		}
		out += string(abc[n])
	}
	return out
}

func zeros(n int) string {
	s := ""
	for range n {
		s += "0"
	}
	return s
}

func TestDecodeHandPackedString(t *testing.T) {
	c, err := DecodeTC(handString())
	if err != nil {
		t.Fatal(err)
	}
	if !c.Purpose(1) || !c.Purpose(2) || c.Purpose(3) {
		t.Fatal("purposes")
	}
	if !c.Vendor(1) || c.Vendor(2) || !c.Vendor(3) || c.Vendor(4) || c.Vendor(0) {
		t.Fatal("vendors")
	}
}

func TestEncoderAndRangeRoundTrip(t *testing.T) {
	for _, ranged := range []bool{false, true} {
		c, err := DecodeTC(EncodeTC([]int{1, 3, 24}, []int{12, 13, 14, 700}, ranged))
		if err != nil {
			t.Fatal(err)
		}
		if !c.Purpose(24) || c.Purpose(2) || !c.Vendor(13) || !c.Vendor(700) || c.Vendor(15) || c.Vendor(699) {
			t.Fatalf("ranged=%v", ranged)
		}
	}
}

func TestBrokenStringsAreErrors(t *testing.T) {
	good := EncodeTC([]int{1}, []int{5000}, false)
	for _, s := range []string{"", "C", "!!!!", "BOEFEAyOEFEAyAHABDENAI4AAAB9vABAASA", good[:60], good[:len(good)-20]} {
		if _, err := DecodeTC(s); err == nil {
			t.Errorf("%.12q accepted", s)
		}
	}
	if _, err := DecodeTC(good + ".extra"); err != nil {
		t.Error("segments after the core string must be allowed")
	}
}
