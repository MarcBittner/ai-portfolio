package gate

import (
	"bytes"
	"encoding/json"
	"strings"
)

// Run is the one entry point of the command and of the page, so both give the same bytes.
func Run(plan []byte, fleetCSV string, opt Options) (Report, []byte, error) {
	fleet, err := ReadFleet(strings.NewReader(fleetCSV))
	if err != nil {
		return Report{}, nil, err
	}
	rep, err := Check(plan, fleet, opt)
	if err != nil {
		return Report{}, nil, err
	}
	var b bytes.Buffer
	e := json.NewEncoder(&b)
	e.SetEscapeHTML(false)
	e.SetIndent("", " ")
	err = e.Encode(rep)
	return rep, b.Bytes(), err
}
