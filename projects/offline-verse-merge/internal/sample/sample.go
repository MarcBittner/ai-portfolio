// Package sample holds the practice project: one chapter and the files of two
// devices that worked on it without a connection.
package sample

import (
	_ "embed"
	"strings"
)

//go:embed ruth.usfm
var Base string

// FirstRevision is the revision both devices took with them.
const FirstRevision = 12

type Device struct {
	ID, Name, Story, Text string
}

func edit(pairs ...string) string {
	s := Base
	for i := 0; i < len(pairs); i += 2 {
		if strings.Count(s, pairs[i]) != 1 {
			panic("sample edit does not match once: " + pairs[i])
		}
		s = strings.Replace(s, pairs[i], pairs[i+1], 1)
	}
	return s
}

// Laptop: seven verses reworded, one of them by joining 8 and 9.
var laptop = edit(
	"They reached Moab and stayed there.", "They came to Moab and settled there.",
	"The woman was left without her sons and her husband.", "So Naomi had lost her husband and both her sons.",
	`\v 8 Naomi said to them, "Go back, each of you, to your mother's house. May the Lord be kind to you, as you were kind to me and to those who died.
\v 9 May he give each of you a home with a new husband." She kissed them, and they cried aloud.`,
	`\v 8-9 Naomi kissed them and said, "You were kind to me and to those who died. May the Lord be as kind to you, and give each of you a new husband and a home. Go back to your mothers." They cried aloud.`,
	"Where you stay, I will stay. Your people", "Where you sleep, I will sleep. Your people",
	"The whole town was stirred,", "The whole town talked about them,",
	"Call me Mara, for", `Call me Mara,\f + \fr 1:20 \ft Naomi sounds like "pleasant", Mara like "bitter".\f* for`,
)

// Tablet: its file stops after verse 20.
var tablet = func() string {
	s := edit(
		"They reached Moab and stayed there.", "They came to Moab and settled there.",
		"The woman was left without her sons and her husband.", "Now the mother was alone, with no sons and no husband.",
		"She kissed them, and they cried aloud.", "Then she kissed them goodbye, and they wept loudly.",
		"I am too old to have a husband.", "I am too old to marry again.",
		`\s The two women arrive`, `\s Naomi and Ruth reach Bethlehem`,
	)
	return s[:strings.Index(s, `\v 21 `)]
}()

var Devices = []Device{
	{"laptop", "Town laptop", "Three weeks in the town office without a connection. Joined verses 8 and 9, because in this language the kiss has to come first.", laptop},
	{"tablet", "Village tablet", "Three weeks in the village. Its battery died while saving, so the file stops after verse 20.", tablet},
}
