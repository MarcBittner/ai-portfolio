package gw

import "fmt"

const (
	ModeOff        = "off"
	ModeSchemaOnly = "schema-only"
	ModeRedacted   = "redacted"
)

type Workspace struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Mode  string `json:"mode"`
	Local bool   `json:"local"`
	Note  string `json:"note"`
}

func ValidMode(m string) bool {
	return m == ModeOff || m == ModeSchemaOnly || m == ModeRedacted
}

type Decision struct {
	Allowed bool
	Mode    string
	Reason  string
}

func Decide(w Workspace) Decision {
	switch w.Mode {
	case ModeOff:
		return Decision{false, w.Mode, fmt.Sprintf("AI is switched off for %q; nothing was sent anywhere", w.Name)}
	case ModeSchemaOnly:
		return Decision{true, w.Mode, "assistant sees column names and types only, no values"}
	case ModeRedacted:
		return Decision{true, w.Mode, "assistant sees a sample with every sensitive column masked"}
	}
	return Decision{false, w.Mode, "unknown mode, refused"}
}
