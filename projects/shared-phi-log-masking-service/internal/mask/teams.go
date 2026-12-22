package mask

type Team struct {
	ID     string   `json:"id"`
	Name   string   `json:"name"`
	Policy Policy   `json:"policy"`
	Sample []string `json:"sample"`
}

// Teams holds invented product teams and invented traffic.
var Teams = []Team{
	{
		ID: "claims-intake", Name: "Claims intake",
		Policy: Policy{Detect: []string{"mbi", "ssn", "dob"}, Replace: "token", SkipFields: []string{"claim_id"}},
		Sample: []string{
			`INFO claim received claim_id=CLM-204417 mbi=3GH5TU7WY22 amount=182.40`,
			`WARN eligibility lookup retried mbi=3GH5-TU7-WY22 attempt=2`,
			`ERROR 837 parse failed claim_id=CLM-204418 note="member 7KM2NP4QR18 called, dob: 1948-03-02"`,
			`INFO adjudication queued claim_id=CLM-204419 subscriber_ssn=900-12-3456`,
		},
	},
	{
		ID: "eligibility-api", Name: "Eligibility API",
		Policy: Policy{Detect: []string{"mbi", "ssn", "dob"}, Replace: "label", SkipFields: []string{}},
		Sample: []string{
			`INFO GET /v1/eligibility?mbi=4TC8RE2FH90 status=200 ms=41`,
			`DEBUG request body {"mbi":"7KM2NP4QR18","birthDate":"1951-11-23","plan":"Part B"}`,
			`ERROR upstream timeout for beneficiary 4TC8-RE2-FH90 trace=9f2c`,
		},
	},
	{
		ID: "appeals-portal", Name: "Appeals portal",
		Policy: Policy{Detect: []string{"mbi", "ssn", "dob", "email"}, Replace: "token", SkipFields: []string{}},
		Sample: []string{
			`INFO appeal filed appeal_id=AP-7781 email=pat.rivera@example.org mbi=3GH5TU7WY22`,
			`WARN letter bounced to=pat.rivera@example.org appeal_id=AP-7781`,
			`INFO status page viewed appeal_id=AP-7781 dob=02/14/1946`,
		},
	},
}

func TeamByID(id string) (Team, bool) {
	for _, t := range Teams {
		if t.ID == id {
			return t, true
		}
	}
	return Team{}, false
}
