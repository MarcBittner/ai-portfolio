// Package rtb reads OpenRTB in-app bid requests and decides what may leave the exchange.
package rtb

import (
	"encoding/base64"
	"errors"
	"strings"
)

// Consent is the part of a TCF v2 core string that decides whether a buyer may get personal data.
type Consent struct {
	purposes uint32
	vendors  map[int]bool
}

func (c Consent) Purpose(n int) bool { return n >= 1 && n <= 24 && c.purposes&(1<<n) != 0 }
func (c Consent) Vendor(id int) bool { return c.vendors[id] }

var errShort = errors.New("the consent string ends too early")

// bits reads base64url six bits at a time: some consent tools pad a string to whole bytes, some do not.
type bits struct {
	s   string
	pos int
	err error
}

func (r *bits) read(n int) int {
	v := 0
	for ; n > 0; n-- {
		if r.pos >= len(r.s)*6 {
			r.err = errShort
			return 0
		}
		v = v<<1 | strings.IndexByte(alphabet, r.s[r.pos/6])>>(5-r.pos%6)&1
		r.pos++
	}
	return v
}

const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"

// DecodeTC reads the core segment of a TCF v2 string: purpose consents and vendor consents.
func DecodeTC(s string) (Consent, error) {
	core, _, _ := strings.Cut(strings.TrimSpace(s), ".")
	core = strings.TrimRight(core, "=")
	if strings.Trim(core, alphabet) != "" {
		return Consent{}, errors.New("the consent string is not base64url")
	}
	r := &bits{s: core}
	if v := r.read(6); r.err == nil && v != 2 {
		return Consent{}, errors.New("the consent string is not TCF version 2")
	}
	r.pos = 152
	c := Consent{vendors: map[int]bool{}}
	for p := 1; p <= 24; p++ {
		c.purposes |= uint32(r.read(1)) << p
	}
	r.pos += 24 + 1 + 12
	last := r.read(16)
	if r.read(1) == 0 {
		for id := 1; id <= last && r.err == nil; id++ {
			if r.read(1) == 1 {
				c.vendors[id] = true
			}
		}
	} else {
		for n := r.read(12); n > 0 && r.err == nil; n-- {
			isRange := r.read(1) == 1
			from := r.read(16)
			to := from
			if isRange {
				to = r.read(16)
			}
			for id := from; id <= to && id <= last; id++ {
				c.vendors[id] = true
			}
		}
	}
	return c, r.err
}

// EncodeTC writes a core string for the invented traffic and the tests.
func EncodeTC(purposes, vendors []int, ranged bool) string {
	var out []byte
	n := 0
	put := func(v, width int) {
		for i := width - 1; i >= 0; i-- {
			if n%8 == 0 {
				out = append(out, 0)
			}
			out[n/8] |= byte(v>>i&1) << (7 - n%8)
			n++
		}
	}
	has := func(list []int, x int) int {
		for _, v := range list {
			if v == x {
				return 1
			}
		}
		return 0
	}
	put(2, 6)
	for range 146 {
		put(0, 1)
	}
	for p := 1; p <= 24; p++ {
		put(has(purposes, p), 1)
	}
	put(0, 24+1+12)
	last := 0
	for _, v := range vendors {
		last = max(last, v)
	}
	put(last, 16)
	if ranged {
		put(1, 1)
		put(len(vendors), 12)
		for _, v := range vendors {
			put(0, 1)
			put(v, 16)
		}
	} else {
		put(0, 1)
		for id := 1; id <= last; id++ {
			put(has(vendors, id), 1)
		}
	}
	return base64.RawURLEncoding.EncodeToString(out)
}
