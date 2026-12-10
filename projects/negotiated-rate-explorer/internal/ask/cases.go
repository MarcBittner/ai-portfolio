package ask

import "rateexplorer/internal/rates"

type Case struct {
	Question string
	Want     rates.Filter
}

// Cases are the labelled questions the eval command scores. An empty Want means the reader must decline.
var Cases = []Case{
	{"What do payers pay for a knee MRI in the West?", rates.Filter{Code: "73721", Region: "West"}},
	{"Compare colonoscopy rates on PPO plans in the Midwest", rates.Filter{Code: "45378", Region: "Midwest", Plan: "PPO"}},
	{"How much does Crestline pay for a head CT in the South?", rates.Filter{Code: "70450", Region: "South", Payer: "Crestline"}},
	{"Inpatient knee replacement rates in the Northeast", rates.Filter{Code: "470", Region: "Northeast"}},
	{"surgeon fee for a knee replacement, Foxglove", rates.Filter{Code: "27447", Payer: "Foxglove"}},
	{"ER visit cost on HMO plans", rates.Filter{Code: "99285", Plan: "HMO"}},
	{"mammogram prices at Evergreen", rates.Filter{Code: "77067", Payer: "Evergreen"}},
	{"EKG rates, Beacon, western region", rates.Filter{Code: "93000", Region: "West", Payer: "Beacon"}},
	{"What is the spread on a metabolic panel?", rates.Filter{Code: "80053"}},
	{"office visit rates for Alder EPO members in New England", rates.Filter{Code: "99213", Region: "Northeast", Plan: "EPO", Payer: "Alder"}},
	{"What does a vaginal delivery cost with Dovetail?", rates.Filter{Code: "59400", Payer: "Dovetail"}},
	{"What is the weather in Boston?", rates.Filter{}},
	{"Which payer is best?", rates.Filter{}},
}
