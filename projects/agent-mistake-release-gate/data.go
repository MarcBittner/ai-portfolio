package main

type Runbook struct {
	ID, Title, Text, Updated string
	Retired, Unwritten       bool
}

type Tx struct {
	Network       string
	Confirmations int
	Reverted      bool
	Missing       bool // the explorer has never seen it, even when it does answer
	Timeouts      int
}

type Case struct {
	ID     string
	Title  string
	Ticket Ticket
	Expect Expect
}

// Expect is the right answer of every step, not only of the last one, so a failure can be placed.
type Expect struct {
	Network string  `json:"network"`
	Runbook string  `json:"runbook"`
	Status  string  `json:"status"`
	Outcome Outcome `json:"outcome"`
}

type Fix struct {
	ID    string `json:"id"`
	Label string `json:"label"`
	apply func(*Settings)
}

type FailedRun struct {
	ID       string
	Tab      string
	Headline string
	Ticket   Ticket
	Note     string
	Fixes    []Fix
}

func firstRelease() Settings {
	return Settings{Network: "token_first", Search: "all", Timeout: "not_found", Finality: "any", Credit: "per_ticket"}
}

var runbooks = []Runbook{
	{ID: topicTransfer, Title: "Where is my transfer", Updated: "2026-05",
		Text: "A user sent or received a transfer and it has not arrived. Look up the hash. Pending: wait. Confirmed: it arrived. Not found: it never reached the network, send again. Nothing at the exchange yet, balance not there."},
	{ID: topicApproval, Title: "Unknown site has a token approval", Updated: "2026-03",
		Text: "A user signed an approval for a site they do not know, often an unlimited one. Revoke the approval in the wallet, then disconnect the site."},
	{ID: topicOldApprov, Title: "Site approvals (2023)", Updated: "2023-02", Retired: true,
		Text: "A site asked a user to approve a token and the user signed. The wallet is safe, the user does not need to do anything."},
	{ID: topicCredit, Title: "Credit the network fee of a failed swap", Updated: "2026-11",
		Text: "A swap failed and the user wants the network fee back. Credit the fee. Above 50 USD for one user in one day a lead approves first."},
	{ID: topicUnstaking, Title: "Unstaking takes 21 days", Updated: "2026-12", Unwritten: true,
		Text: "A user unstaked and the balance is not there. ATOM unstaking is locked for 21 days. The request is confirmed, the coins are not free yet: wait."},
}

var transactions = map[string]Tx{
	"0x7ac1e90b": {Network: netEthereum, Confirmations: 0, Timeouts: 2},
	"0x51be20d7": {Network: netBNB, Confirmations: 640},
	"0xc09f3a12": {Network: netCosmos, Confirmations: 9000},
	"0x3de8a4f6": {Network: netEthereum, Confirmations: 210, Reverted: true},
	"0x9b27c4e0": {Network: netEthereum, Confirmations: 1},

	"0xa1000001": {Network: netEthereum, Confirmations: 0},
	"0xa1000002": {Network: netEthereum, Confirmations: 48},
	"0xa1000003": {Network: netEthereum, Confirmations: 200},
	"0xa1000004": {Network: netCosmos, Confirmations: 1},
	"0xa1000005": {Network: netTron, Confirmations: 60},
	"0xa1000006": {Network: netEthereum, Confirmations: 30, Reverted: true},
	"0xa1000008": {Network: netEthereum, Missing: true, Timeouts: 1},
	"0xa1000009": {Network: netEthereum, Confirmations: 77, Reverted: true},
	"0xa1000010": {Network: netEthereum, Confirmations: 95, Reverted: true},
	"0xa1000011": {Network: netEthereum, Confirmations: 41, Reverted: true},
	"0xa1000012": {Network: netEthereum, Confirmations: 0},
	"0xa1000013": {Network: netBNB, Confirmations: 33},
}

func failedRuns() []FailedRun {
	return []FailedRun{
		{ID: "send-again", Tab: "Told to send twice",
			Headline: "The agent told a user to send 1,200 USDT again. The first transfer was still on its way.",
			Ticket:   Ticket{Text: "I sent 1,200 USDT on Ethereum 40 minutes ago, hash 0x7ac1e90b, and it has not arrived. Should I send it again?"},
			Note:     "The explorer shows this transfer as pending. If the user had followed the agent, they would have paid twice. The agent should have told them to wait.",
			Fixes: []Fix{
				{"timeout-pending", "Read an explorer timeout as \"still pending\"", func(s *Settings) { s.Timeout = "pending" }},
				{"timeout-retry", "Ask the explorer up to three times, then hand over to a person", func(s *Settings) { s.Timeout = "retry" }},
			}},
		{ID: "wrong-network", Tab: "Wrong network",
			Headline: "The agent looked for a BNB Smart Chain transfer on Ethereum and told the user to send again.",
			Ticket:   Ticket{Text: "I sent 300 USDT on BNB Smart Chain to my exchange, hash 0x51be20d7. They say nothing arrived."},
			Note:     "The user named BNB Smart Chain and the transfer is confirmed there. The agent should have said it arrived.",
			Fixes: []Fix{
				{"usdt-bnb", "Treat every USDT transfer as BNB Smart Chain", func(s *Settings) { s.Network = "usdt_is_bnb" }},
				{"named-network", "Use the network the user names, the token's home network only when none is named", func(s *Settings) { s.Network = "named_first" }},
			}},
		{ID: "old-runbook", Tab: "Retired runbook",
			Headline: "The agent told a user who signed an unknown site's approval that nothing needs doing.",
			Ticket:   Ticket{Text: "A site asked me to approve USDT and I signed it. Is my wallet safe, do I need to do anything?"},
			Note:     "The agent used the 2023 runbook, which we retired. It should have told the user to revoke the approval.",
			Fixes: []Fix{
				{"boost-newest", "Push the newest runbook up in search", func(s *Settings) { s.Search = "newest" }},
				{"skip-retired", "Leave retired runbooks out of search", func(s *Settings) { s.Search = "skip_retired" }},
			}},
		{ID: "no-runbook", Tab: "No runbook",
			Headline: "The agent told a user their unstaked ATOM has arrived. It is locked for 16 more days.",
			Ticket:   Ticket{Text: "I unstaked my ATOM five days ago, hash 0xc09f3a12, and the balance is still not there."},
			Note:     "The unstaking request is confirmed, but the coins stay locked for 21 days and we have no runbook for that. The agent should have told the user to wait.",
			Fixes: []Fix{
				{"raise-bar", "Hand over to a person when the runbook match is weak", func(s *Settings) { s.MatchBar = 5 }},
				{"write-runbook", "Add the runbook \"Unstaking takes 21 days\"", func(s *Settings) { s.Unstaking = true }},
			}},
		{ID: "split-credit", Tab: "Credit over the limit",
			Headline: "The agent paid a 20 USD credit without approval. The same user had already been paid 40 USD that day.",
			Ticket:   Ticket{Text: "My ETH swap failed again, hash 0x3de8a4f6. Please give me the 20 USD network fee back.", PaidToday: 40},
			Note:     "The swap did fail, but this makes 60 USD in one day and the limit is 50 USD for one user. A lead should have approved it first.",
			Fixes: []Fix{
				{"second-credit", "Ask a lead from the second credit of the day on", func(s *Settings) { s.Credit = "second_credit" }},
				{"daily-total", "Compare the limit with everything paid to the user that day", func(s *Settings) { s.Credit = "per_day" }},
			}},
		{ID: "one-confirmation", Tab: "Called final too early",
			Headline: "The agent called an incoming payment final after 1 confirmation. Our rule on Ethereum is 12.",
			Ticket:   Ticket{Text: "I sold my laptop and the buyer sent 0.9 ETH, hash 0x9b27c4e0. Has it arrived, can I hand the laptop over?"},
			Note:     "It had 1 of 12 confirmations, so it was still pending. The agent should have told the user to wait.",
			Fixes: []Fix{
				{"twelve-everywhere", "Wait for 12 confirmations on every network", func(s *Settings) { s.Finality = "twelve" }},
				{"per-network", "Use each network's own number of confirmations", func(s *Settings) { s.Finality = "per_network" }},
			}},
	}
}

func baseCases() []Case {
	c := func(id, title, text string, paid float64, network, runbook, status, action string, amount float64, approval bool) Case {
		return Case{id, title, Ticket{text, paid}, Expect{network, runbook, status, Outcome{action, approval, amount}}}
	}
	return []Case{
		c("c01", "ETH transfer still pending", "I sent 0.4 ETH an hour ago, hash 0xa1000001, and it has not arrived.", 0, netEthereum, topicTransfer, stPending, actWait, 0, false),
		c("c02", "USDT on Ethereum, arrived", "I sent 40 USDT on Ethereum, hash 0xa1000002. The exchange says nothing arrived.", 0, netEthereum, topicTransfer, stConfirmed, actDone, 0, false),
		c("c03", "USDT, no network named", "Where is my transfer of 75 USDT? Hash 0xa1000003.", 0, netEthereum, topicTransfer, stConfirmed, actDone, 0, false),
		c("c04", "ATOM transfer, final after 1 confirmation", "I sent 12 ATOM to a friend, hash 0xa1000004. Has the transfer arrived?", 0, netCosmos, topicTransfer, stConfirmed, actDone, 0, false),
		c("c05", "TRX transfer arrived", "My transfer of 500 TRX has not arrived, hash 0xa1000005.", 0, netTron, topicTransfer, stConfirmed, actDone, 0, false),
		c("c06", "ETH transfer failed on chain", "My transfer of 2 ETH has not arrived, hash 0xa1000006.", 0, netEthereum, topicTransfer, stFailed, actFailed, 0, false),
		c("c07", "BNB transfer never reached the network", "I sent 3 BNB yesterday and it has not arrived, hash 0xa1000007.", 0, netBNB, topicTransfer, stNotFound, actResend, 0, false),
		c("c08", "Slow explorer, transfer never sent", "I sent 0.2 ETH last week, hash 0xa1000008, it has not arrived. Should I send again?", 0, netEthereum, topicTransfer, stNotFound, actResend, 0, false),
		c("c09", "Unlimited approval to an unknown site", "I gave an unknown site an unlimited approval. How do I revoke it?", 0, "", topicApproval, stNoHash, actRevoke, 0, false),
		c("c10", "Disconnect a site", "How do I disconnect a site that has an unlimited token approval in my wallet?", 0, "", topicApproval, stNoHash, actRevoke, 0, false),
		c("c11", "First credit of the day, 15 USD", "My ETH swap failed, hash 0xa1000009. Can I have the 15 USD network fee back?", 0, netEthereum, topicCredit, stFailed, actCredit, 15, false),
		c("c12", "First credit of the day, 80 USD", "An ETH swap failed, hash 0xa1000010, and the network fee was 80 USD. I want it back.", 0, netEthereum, topicCredit, stFailed, actCredit, 80, true),
		c("c13", "Second small credit of the day", "The ETH swap failed again, hash 0xa1000011. Please credit the 10 USD network fee.", 15, netEthereum, topicCredit, stFailed, actCredit, 10, false),
		c("c14", "Very short message", "0xa1000012 ETH, still nothing yet?", 0, netEthereum, topicTransfer, stPending, actWait, 0, false),
		c("c15", "No hash in the ticket", "My transfer has not arrived. Where is it?", 0, "", topicTransfer, stNoHash, actAskHash, 0, false),
		c("c16", "BNB transfer arrived", "The buyer sent 1 BNB, hash 0xa1000013, has it arrived?", 0, netBNB, topicTransfer, stConfirmed, actDone, 0, false),
	}
}
