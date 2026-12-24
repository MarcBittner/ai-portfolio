package main

// Every household, person and document below is invented.

type Para struct {
	ID      string `json:"id"`
	Section string `json:"section,omitempty"`
	Text    string `json:"text"`
}

type Doc struct {
	ID     string `json:"id"`
	Title  string `json:"title"`
	Dated  string `json:"dated"`
	Signed bool   `json:"signed"`
	Paras  []Para `json:"paras"`
}

type Field struct {
	Key     string `json:"key"`
	Label   string `json:"label"`
	Section string `json:"section"`
	Kind    string `json:"kind"` // age, person or money
}

type Trust struct {
	ID     string  `json:"id"`
	Name   string  `json:"name"`
	Fields []Field `json:"fields"`
	Docs   []Doc   `json:"docs"` // in date order
}

const none = "None"

var (
	age     = Field{"age", "Distribution age", "4.2", "age"}
	trustee = Field{"trustee", "Successor trustee", "7.1", "person"}
	protect = Field{"protector", "Trust protector", "9.1", "person"}
	gift    = Field{"gift", "Charitable bequest", "3.1", "money"}
)

func doc(id, title, dated string, signed bool, paras ...Para) Doc {
	for i := range paras {
		paras[i].ID = id + "." + string(rune('a'+i))
	}
	return Doc{id, title, dated, signed, paras}
}

func p(section, text string) Para { return Para{Section: section, Text: text} }

var trusts = []Trust{
	{ID: "hollis", Name: "Hollis Family Trust", Fields: []Field{age, trustee}, Docs: []Doc{
		doc("hollis-0", "Trust Agreement", "2011-03-04", true,
			p("4.2", "Section 4.2. When a beneficiary reaches age twenty-five, the Trustee shall distribute that beneficiary's share outright."),
			p("7.1", "Section 7.1. Dana Whitcomb shall serve as successor Trustee.")),
		doc("hollis-1", "First Amendment", "2015-06-12", true,
			p("4.2", `Section 4.2 is amended by substituting "thirty" for "twenty-five".`)),
		doc("hollis-2", "Second Amendment", "2019-09-30", true,
			p("4.2", "Section 4.2 is deleted in its entirety and replaced with the following: When a beneficiary reaches age thirty-five, the Trustee shall distribute that beneficiary's share outright.")),
		doc("hollis-3", "Third Amendment", "2022-01-18", true,
			p("", "The Second Amendment dated September 30, 2019 is hereby revoked in all respects.")),
	}},
	{ID: "adeyemi", Name: "Adeyemi Family Trust", Fields: []Field{age, trustee, protect}, Docs: []Doc{
		doc("adeyemi-0", "Trust Agreement", "2013-05-20", true,
			p("4.2", "Section 4.2. When a beneficiary reaches age twenty-one, the Trustee shall distribute that beneficiary's share outright."),
			p("7.1", "Section 7.1. Ruth Lindqvist shall serve as successor Trustee."),
			p("9.1", "Section 9.1. Simon Achterberg shall serve as Trust Protector.")),
		doc("adeyemi-1", "First Amendment", "2018-11-02", true,
			p("4.2", `Section 4.2 is amended by substituting "twenty-eight" for "twenty-one".`),
			p("7.1", "Notwithstanding Section 7.1, upon the Grantor's incapacity Jonah Abara is to act in the place of the successor previously named.")),
		doc("adeyemi-2", "Second Amendment (unsigned draft)", "2024-02-09", false,
			p("7.1", "Section 7.1 is deleted in its entirety and replaced with the following: Celia Brandt shall serve as successor Trustee.")),
	}},
	{ID: "marrow", Name: "Marrow Dynasty Trust", Fields: []Field{protect, gift}, Docs: []Doc{
		doc("marrow-0", "Trust Agreement", "2009-08-15", true,
			p("3.1", "Section 3.1. The Trustee shall distribute $50,000 to Harbor Hill School."),
			p("9.1", "Section 9.1. Owen Castell shall serve as Trust Protector.")),
		doc("marrow-1", "Amended and Restated Trust Agreement", "2020-04-01", true,
			p("", "This trust agreement is amended and restated in its entirety, and replaces all prior provisions."),
			p("3.1", "Section 3.1. The Trustee shall distribute $75,000 to Harbor Hill School.")),
	}},
	{ID: "quillen", Name: "Quillen Irrevocable Trust", Fields: []Field{age, trustee}, Docs: []Doc{
		doc("quillen-0", "Trust Agreement", "2014-10-07", true,
			p("4.2", "Section 4.2. When a beneficiary attains the age of thirty, the Trustee shall distribute that beneficiary's share outright."),
			p("7.1", "Section 7.1. Marcus Oyelaran shall serve as successor Trustee.")),
		doc("quillen-1", "First Amendment", "2017-02-21", true,
			p("7.1", "Section 7.1 is deleted in its entirety and replaced with the following: Helen Sato shall serve as successor Trustee.")),
		doc("quillen-2", "Second Amendment (unsigned draft)", "2023-07-14", false,
			p("4.2", "Section 4.2 is deleted in its entirety and replaced with the following: When a beneficiary attains the age of forty, the Trustee shall distribute that beneficiary's share outright.")),
	}},
	{ID: "vance", Name: "Vance Grandchildren's Trust", Fields: []Field{trustee, age, gift}, Docs: []Doc{
		doc("vance-0", "Trust Agreement", "2012-12-03", true,
			p("3.1", "Section 3.1. The Trustee shall distribute $10,000 to Cedar Road Library."),
			p("4.2", "Section 4.2. When a beneficiary reaches age twenty-five, the Trustee shall distribute that beneficiary's share outright."),
			p("7.1", "Section 7.1. Paul Reyes shall serve as successor Trustee.")),
		doc("vance-1", "First Amendment", "2016-03-29", true,
			p("7.1", "Notwithstanding Section 7.1, upon the Grantor's incapacity Priya Raman is to act in the place of the successor previously named.")),
		doc("vance-2", "Second Amendment", "2021-08-11", true,
			p("3.1", `Section 3.1 is amended by substituting "$25,000" for "$10,000".`)),
	}},
}

type Case struct {
	Trust    string `json:"trust"`
	Field    string `json:"field"`
	Expected string `json:"expected"`
	Why      string `json:"why"`
	Source   string `json:"source"`
}

// The starting suite. Adeyemi's successor trustee is deliberately absent: nobody has verified it yet.
var seedCases = []Case{
	{"hollis", "age", "30", "Revoking the Second Amendment brings the First back", "seed"},
	{"hollis", "trustee", "Dana Whitcomb", "Never amended", "seed"},
	{"adeyemi", "age", "28", "Word substitution", "seed"},
	{"adeyemi", "protector", "Simon Achterberg", "Never amended", "seed"},
	{"marrow", "protector", none, "Restatement drops the protector", "seed"},
	{"marrow", "gift", "$75,000", "Restatement changes the amount", "seed"},
	{"quillen", "age", "30", "A later draft was never signed", "seed"},
	{"quillen", "trustee", "Helen Sato", "Section replaced", "seed"},
	{"vance", "trustee", "Priya Raman", "Amended with a \"Notwithstanding\" clause", "seed"},
	{"vance", "age", "25", "Never amended", "seed"},
	{"vance", "gift", "$25,000", "Amount substitution", "seed"},
}

func findTrust(id string) *Trust {
	for i := range trusts {
		if trusts[i].ID == id {
			return &trusts[i]
		}
	}
	return nil
}
