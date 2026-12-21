package gw

type Column struct {
	Name string `json:"name"`
	Type string `json:"type"`
	Tag  string `json:"tag"`
}

type Dataset struct {
	Name    string     `json:"name"`
	Columns []Column   `json:"columns"`
	Rows    [][]string `json:"rows"`
}

func Datasets() map[string]*Dataset {
	return map[string]*Dataset{
		"clinic_visits": {
			"clinic_visits",
			[]Column{
				{"patient_name", "string", "pii"},
				{"patient_id", "string", "pii"},
				{"region", "string", "none"},
				{"visit_month", "string", "none"},
				{"charge", "number", "none"},
			},
			[][]string{
				{"Imogen Falk", "P-10442", "north", "2024-01", "182.50"},
				{"Tomas Wren", "P-10871", "north", "2024-02", "96.00"},
				{"Aiko Marsh", "P-11203", "south", "2024-01", "240.25"},
				{"Dara Quill", "P-11920", "south", "2024-03", "75.75"},
				{"Hollis Pike", "P-12007", "east", "2024-02", "310.00"},
				{"Neve Ostrander", "P-12388", "east", "2024-03", "128.40"},
			},
		},
		"survey_responses": {
			"survey_responses",
			[]Column{
				{"respondent_email", "string", "pii"},
				{"segment", "string", "none"},
				{"score", "number", "none"},
			},
			[][]string{
				{"ines.vale@example.org", "retail", "8"},
				{"corin.hush@example.org", "retail", "6"},
				{"mabel.sorn@example.org", "wholesale", "9"},
				{"jory.tench@example.org", "wholesale", "4"},
			},
		},
	}
}
