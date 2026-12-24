// Package plan holds the rules: which answers a model plan has, which checks read them,
// and which section sign-offs still hold after an answer moves.
package plan

type Kind string

const (
	Date   Kind = "DATE"
	Choice Kind = "CHOICE"
	Whole  Kind = "WHOLE"
	Money  Kind = "MONEY"
)

type Option struct{ Value, Label string }

type Question struct {
	ID, Section, Label, Hint string
	Kind                     Kind
	Options                  []Option
	// Max is the largest value accepted for Whole and Money.
	Max int64
	// neededWhen is nil for a question every plan must answer.
	neededWhen func(*reader) bool
}

type Section struct{ ID, Name, Lead string }

var Sections = []Section{
	{"timeline", "Timeline", "Timeline lead"},
	{"participants", "Participants", "Participants lead"},
	{"beneficiaries", "Beneficiaries", "Beneficiaries lead"},
	{"payment", "Payment", "Payment lead"},
	{"operations", "Operations", "Operations lead"},
	{"evaluation", "Evaluation", "Evaluation lead"},
}

const ModelLead = "Model lead"

func voluntary(r *reader) bool   { return r.choice("participation") == "voluntary" }
func prospective(r *reader) bool { return r.choice("alignment") == "prospective" }
func costShare(r *reader) bool   { return r.choice("cost_sharing") == "yes" }
func twoSided(r *reader) bool    { return r.choice("risk") == "two_sided" }
func throughClaims(r *reader) bool {
	c := r.choice("payment_route")
	return c == "claims" || c == "both"
}

var yesNo = []Option{{"yes", "Yes"}, {"no", "No"}}

var Questions = []Question{
	{ID: "announce", Section: "timeline", Label: "Model announced", Kind: Date},
	{ID: "apps_open", Section: "timeline", Label: "Applications open", Kind: Date, Hint: "Only for a voluntary model.", neededWhen: voluntary},
	{ID: "apps_close", Section: "timeline", Label: "Applications close", Kind: Date, Hint: "Only for a voluntary model.", neededWhen: voluntary},
	{ID: "perf_start", Section: "timeline", Label: "Performance period starts", Kind: Date},
	{ID: "perf_end", Section: "timeline", Label: "Performance period ends", Kind: Date},

	{ID: "participation", Section: "participants", Label: "Participation", Kind: Choice, Options: []Option{{"voluntary", "Voluntary"}, {"mandatory", "Mandatory"}}},
	{ID: "agreement", Section: "participants", Label: "Agreement with participants", Kind: Choice, Options: []Option{{"participation", "Participation agreement"}, {"cooperative", "Cooperative agreement"}, {"regulation", "None, set by regulation"}}},
	{ID: "agreements_due", Section: "participants", Label: "Agreements signed by", Kind: Date, Hint: "Only for a voluntary model.", neededWhen: voluntary},
	{ID: "expected", Section: "participants", Label: "Expected participants", Kind: Whole, Max: 1_000_000},
	{ID: "risk", Section: "participants", Label: "Participant risk", Kind: Choice, Options: []Option{{"upside", "Upside only"}, {"two_sided", "Two-sided"}}},

	{ID: "alignment", Section: "beneficiaries", Label: "Beneficiary alignment", Kind: Choice, Options: []Option{{"prospective", "Prospective"}, {"retrospective", "Retrospective"}}},
	{ID: "alignment_list", Section: "beneficiaries", Label: "First alignment list sent", Kind: Date, Hint: "Only for prospective alignment.", neededWhen: prospective},
	{ID: "aligned", Section: "beneficiaries", Label: "Aligned beneficiaries", Kind: Whole, Max: 100_000_000},
	{ID: "cost_sharing", Section: "beneficiaries", Label: "Does beneficiary cost sharing change?", Kind: Choice, Options: yesNo},
	{ID: "notice", Section: "beneficiaries", Label: "Beneficiary notice mailed", Kind: Date, Hint: "Only when cost sharing changes.", neededWhen: costShare},

	{ID: "payment_route", Section: "payment", Label: "How payments are made", Kind: Choice, Options: []Option{{"claims", "Through claims"}, {"outside", "Outside claims"}, {"both", "Both"}}},
	{ID: "first_payment", Section: "payment", Label: "First payment", Kind: Date},
	{ID: "pbpm", Section: "payment", Label: "Payment per beneficiary per month, in dollars", Kind: Money, Max: 100_000},
	{ID: "ceiling", Section: "payment", Label: "Spending ceiling, in millions of dollars", Kind: Money, Max: 1_000_000},
	{ID: "guarantee", Section: "payment", Label: "Is a repayment guarantee required?", Kind: Choice, Options: yesNo},

	{ID: "change_request", Section: "operations", Label: "Claims system change request filed", Kind: Date, Hint: "Only when payments go through claims.", neededWhen: throughClaims},
	{ID: "help_desk", Section: "operations", Label: "Help desk opens", Kind: Date},
	{ID: "first_data", Section: "operations", Label: "First data file to participants", Kind: Date},

	{ID: "comparison", Section: "evaluation", Label: "Comparison group", Kind: Choice, Options: []Option{{"matched", "Matched comparison"}, {"randomized", "Randomized"}}},
	{ID: "baseline", Section: "evaluation", Label: "Baseline data ready", Kind: Date},
}

var byID = func() map[string]Question {
	m := map[string]Question{}
	for _, q := range Questions {
		m[q.ID] = q
	}
	return m
}()

func FindQuestion(id string) (Question, bool) { q, ok := byID[id]; return q, ok }

func FindSection(id string) (Section, bool) {
	for _, s := range Sections {
		if s.ID == id {
			return s, true
		}
	}
	return Section{}, false
}
