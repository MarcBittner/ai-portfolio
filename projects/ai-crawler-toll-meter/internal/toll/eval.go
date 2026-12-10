package toll

type EvalKind struct {
	Kind  string `json:"kind"`
	Right int    `json:"right"`
	Total int    `json:"total"`
}

type EvalReport struct {
	Kinds []EvalKind `json:"kinds"`
	Pass  bool       `json:"pass"`
}

const browser = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"

type evalCase struct {
	kind    string
	req     Request
	status  int
	charged int64
}

var evalCases = []evalCase{
	{"person", Request{"a", "/news/x", browser, "203.0.113.200"}, 200, 0},
	{"person", Request{"b", "/premium/x", browser, "192.0.2.4"}, 200, 0},
	{"paid crawler", Request{"c", "/news/x", "ExampleTrainBot/1.0", "192.0.2.4"}, 200, 12000},
	{"paid crawler", Request{"d", "/premium/x", "SampleAnswerBot/2.1", "198.51.100.9"}, 200, 20000},
	{"paid crawler", Request{"e", "/about", "SampleAnswerBot/2.1", "198.51.100.9"}, 200, 0},
	{"retry", Request{"c", "/news/x", "ExampleTrainBot/1.0", "192.0.2.4"}, 200, 0},
	{"retry", Request{"d", "/premium/x", "SampleAnswerBot/2.1", "198.51.100.9"}, 200, 0},
	{"reused id", Request{"c", "/premium/y", "ExampleTrainBot/1.0", "192.0.2.4"}, 409, 0},
	{"missing id", Request{"", "/news/x", "ExampleTrainBot/1.0", "192.0.2.4"}, 400, 0},
	{"spoofed", Request{"f", "/news/x", "ExampleTrainBot/1.0", "203.0.113.200"}, 403, 0},
	{"spoofed", Request{"g", "/news/x", "SampleAnswerBot/2.1", "192.0.2.4"}, 403, 0},
	{"spoofed", Request{"h", "/news/x", "SampleAnswerBot/2.1", "not-an-ip"}, 403, 0},
	{"no agreement", Request{"i", "/news/x", "DemoShopAgent/0.9", "203.0.113.5"}, 402, 0},
	{"unregistered bot", Request{"j", "/news/x", "python-requests/2.31", "203.0.113.200"}, 402, 0},
	{"unregistered bot", Request{"k", "/news/x", "NimbusFetcher/0.3", "203.0.113.200"}, 402, 0},
	{"unregistered bot", Request{"l", "/news/x", "", "203.0.113.200"}, 402, 0},
}

// Eval replays labelled requests in order through a fresh ledger.
func Eval() EvalReport {
	reg, l := Registry(), NewLedger(100)
	rep := EvalReport{Pass: true}
	at := map[string]int{}
	for _, c := range evalCases {
		i, ok := at[c.kind]
		if !ok {
			i = len(rep.Kinds)
			at[c.kind] = i
			rep.Kinds = append(rep.Kinds, EvalKind{Kind: c.kind})
		}
		d := Handle(reg, l, c.req)
		rep.Kinds[i].Total++
		if d.Status == c.status && d.Charged == c.charged {
			rep.Kinds[i].Right++
		} else {
			rep.Pass = false
		}
	}
	return rep
}
