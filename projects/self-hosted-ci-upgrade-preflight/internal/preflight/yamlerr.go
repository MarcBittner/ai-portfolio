package preflight

import (
	"errors"
	"fmt"
	"regexp"
	"strings"

	"gopkg.in/yaml.v3"
)

var (
	lineNo       = regexp.MustCompile(`line (\d+): `)
	unknownField = regexp.MustCompile(`(?s)field (.+) not found in type`)
	wantedType   = regexp.MustCompile(`(?s)cannot unmarshal .* into (\S+)`)
)

// plainError rewords a YAML error for the person who typed the text; what is "values file" or "manifest".
func plainError(err error, what, examples string) error {
	msg := err.Error()
	var types *yaml.TypeError
	if errors.As(err, &types) {
		msg = types.Errors[0]
	}
	where := "The " + what + ": "
	if m := lineNo.FindStringSubmatch(msg); m != nil {
		where = "Line " + m[1] + ": "
	}
	if m := unknownField.FindStringSubmatch(msg); m != nil {
		return fmt.Errorf("%s%q is not a setting the %s knows", where, m[1], what)
	}
	if m := wantedType.FindStringSubmatch(msg); m != nil {
		switch t := m[1]; {
		case strings.HasPrefix(t, "preflight."):
			return fmt.Errorf("%sexpected settings such as %s", where, examples)
		case t == "bool":
			return fmt.Errorf("%sexpected true or false", where)
		case t == "int":
			return fmt.Errorf("%sexpected a whole number", where)
		case t == "string":
			return fmt.Errorf("%sexpected text", where)
		case strings.HasPrefix(t, "[]"):
			return fmt.Errorf("%sexpected a list, such as [one, two]", where)
		}
		return fmt.Errorf("%sexpected nested settings, indented on the lines below", where)
	}
	if strings.Contains(msg, "already defined") {
		return fmt.Errorf("%sa setting is written twice", where)
	}
	return fmt.Errorf("%snot valid YAML, check the indentation, quotes and brackets", where)
}
