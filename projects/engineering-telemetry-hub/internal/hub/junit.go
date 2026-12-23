package hub

import (
	"encoding/xml"
	"errors"
	"io"
	"math"
	"net/http"
	"strconv"
)

type junitCase struct {
	Name    string    `xml:"name,attr"`
	Class   string    `xml:"classname,attr"`
	Time    string    `xml:"time,attr"`
	Failure *struct{} `xml:"failure"`
	Error   *struct{} `xml:"error"`
	Skipped *struct{} `xml:"skipped"`
}

// ParseJUnit reads <testcase> elements at any depth, so it accepts both
// <testsuite> and <testsuites> roots.
func ParseJUnit(r io.Reader) ([]Case, error) {
	dec := xml.NewDecoder(r)
	var out []Case
	suite := ""
	for {
		tok, err := dec.Token()
		if err == io.EOF {
			return out, nil
		}
		var tooBig *http.MaxBytesError
		if errors.As(err, &tooBig) {
			return nil, err
		}
		if err != nil {
			return nil, invalid("not a JUnit XML report: %v", err)
		}
		el, ok := tok.(xml.StartElement)
		if !ok {
			continue
		}
		switch el.Name.Local {
		case "testsuite":
			for _, a := range el.Attr {
				if a.Name.Local == "name" {
					suite = a.Value
				}
			}
		case "testcase":
			var c junitCase
			if err := dec.DecodeElement(&c, &el); err != nil {
				return nil, invalid("bad testcase: %v", err)
			}
			tc := Case{Suite: c.Class, Name: c.Name, Status: "passed"}
			if tc.Suite == "" {
				tc.Suite = suite
			}
			if c.Failure != nil || c.Error != nil {
				tc.Status = "failed"
			} else if c.Skipped != nil {
				tc.Status = "skipped"
			}
			if c.Time != "" {
				s, err := strconv.ParseFloat(c.Time, 64)
				if err != nil || math.IsNaN(s) || s < 0 || s > 86400 {
					return nil, invalid("test %s has a bad time %q", c.Name, c.Time)
				}
				tc.DurationMS = int(math.Round(s * 1000))
			}
			out = append(out, tc)
			if len(out) > maxCases {
				return nil, invalid("more than %d test cases", maxCases)
			}
		}
	}
}
