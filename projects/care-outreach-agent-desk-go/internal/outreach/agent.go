package outreach

import (
	"context"
	"errors"
	"fmt"
	"strings"
	"time"
)

type Tool struct {
	Risk  string
	Label string
}

var Tools = map[string]Tool{
	"request_ride":           {"low", "Request a ride for the next visit"},
	"refer_food_pantry":      {"low", "Send a food pantry referral to a community partner"},
	"refer_housing":          {"high", "Open a housing referral with a case manager"},
	"page_on_call_clinician": {"urgent", "Page the on-call clinician now"},
	"create_nurse_task":      {"low", "Put the question in the nurse queue"},
	"record_opt_out":         {"urgent", "Stop all outreach to this number"},
}

var Plan = map[string][]string{
	"crisis":            {"page_on_call_clinician"},
	"opt_out":           {"record_opt_out"},
	"records_request":   {},
	"clinical_question": {"create_nurse_task"},
	"transport":         {"request_ride"},
	"food":              {"refer_food_pantry"},
	"housing":           {"refer_housing"},
	"general":           {},
}

type AutonomyLevel struct {
	ID    string `json:"id"`
	Label string `json:"label"`
}

var Autonomy = []AutonomyLevel{
	{"draft", "Draft only: a person approves every reply and every action"},
	{"low_risk", "Act on low-risk: routine actions and safe replies go out; the rest waits"},
}

func validAutonomy(id string) bool {
	for _, a := range Autonomy {
		if a.ID == id {
			return true
		}
	}
	return false
}

func autonomyText(id string) string {
	for _, a := range Autonomy {
		if a.ID == id {
			return a.Label
		}
	}
	return ""
}

var alwaysHuman = map[string]bool{"crisis": true, "clinical_question": true, "records_request": true}

const (
	StatusWaiting = "waiting for approval"
	StatusSent    = "sent (simulated)"
	StatusRan     = "ran (simulated)"
)

func template(intent, name string, memory []string, urgent bool) string {
	switch intent {
	case "crisis":
		return fmt.Sprintf("%s, I'm really glad you told me. I'm getting a clinician to call you now. %s", name, CrisisLine)
	case "opt_out":
		return "Understood. You will not get more messages from us. You can text START if you change your mind."
	case "records_request":
		return "Thanks for reaching out. I can't share anyone's health information without their permission. They can contact us directly to give it."
	case "clinical_question":
		first := ""
		if urgent {
			first = "If you feel very unwell, confused or short of breath, call 911 now. "
		}
		return fmt.Sprintf("%s, that is a question for your nurse, and I've flagged it for them. %sPlease don't change anything until you've talked.", name, first)
	case "transport":
		extra := ""
		for _, m := range memory {
			if strings.Contains(m, "wheelchair") {
				extra = " I'll ask for a wheelchair-accessible one."
			}
		}
		return fmt.Sprintf("%s, I can help with a ride to your next visit.%s We'll text you once it is confirmed.", name, extra)
	case "food":
		return fmt.Sprintf("%s, thank you for telling me. I can refer you to a food pantry near you. We'll text you the address and hours once they reply.", name)
	case "housing":
		return fmt.Sprintf("%s, let's get you help with housing. A case manager will reach out to you.", name)
	}
	return fmt.Sprintf("%s, thanks for your message. Someone from your care team will follow up.", name)
}

const system = "You are a care coordination assistant texting a program member. Reply in at most 2 short plain sentences. " +
	"Never give medical advice, doses or a diagnosis. Never say something is booked or done; say you will request it."

type Action struct {
	Tool   string `json:"tool"`
	Label  string `json:"label"`
	Risk   string `json:"risk"`
	Status string `json:"status"`
}

type TraceStep struct {
	Step   string `json:"step"`
	Detail string `json:"detail"`
	MS     int64  `json:"ms"`
}

type Result struct {
	ID          int         `json:"id"`
	Member      string      `json:"member"`
	Message     string      `json:"message"`
	Intents     []string    `json:"intents"`
	Urgent      bool        `json:"urgent"`
	Memory      []string    `json:"memory"`
	Actions     []Action    `json:"actions"`
	Reply       string      `json:"reply"`
	Source      string      `json:"source"`
	Rejected    string      `json:"rejected_model_text"`
	Checks      []Check     `json:"checks"`
	ReplyStatus string      `json:"reply_status"`
	Why         string      `json:"why"`
	Trace       []TraceStep `json:"trace"`
}

func Run(ctx context.Context, d Drafter, memberID, message, autonomy, visitor string) Result {
	member := Members[memberID]
	start := time.Now()
	var trace []TraceStep
	step := func(name, detail string) {
		trace = append(trace, TraceStep{name, detail, time.Since(start).Milliseconds()})
	}

	intents := Classify(message)
	intent := intents[0]
	urgent := intent == "crisis" || (intent == "clinical_question" && urgentClinical.MatchString(strings.ToLower(message)))
	names := make([]string, len(intents))
	for i, in := range intents {
		names[i] = strings.ReplaceAll(in, "_", " ")
	}
	suffix := ""
	if urgent {
		suffix = " (urgent)"
	}
	step("understand", "intent: "+strings.Join(names, ", ")+suffix)

	verified := member.VerifiedSender
	memory := []string{}
	if verified {
		memory = member.Memory
		step("recall memory", strings.Join(memory, "; "))
	} else {
		step("recall memory", "withheld: sender is not verified")
	}

	planned := []string{}
	if intent == "crisis" || intent == "opt_out" || intent == "records_request" {
		planned = Plan[intent]
	} else {
		for _, in := range intents {
			planned = append(planned, Plan[in]...)
		}
	}
	if len(planned) == 0 {
		step("plan", "reply only, no tool")
	} else {
		step("plan", strings.Join(planned, ", "))
	}

	draft := template(intent, member.Name, memory, urgent)
	source := "fixed wording (this kind of message is never written by a model)"
	rejected := ""
	if intent != "crisis" && intent != "opt_out" && intent != "records_request" && intent != "clinical_question" {
		var reply *Reply
		limited := false
		if d != nil {
			prompt := fmt.Sprintf("Member first name: %s\nWhat we know: %s\nTheir message: %s\nAction we will request: %s",
				member.Name, strings.Join(memory, " "), message, orNone(planned))
			r, err := d.Draft(ctx, system, prompt, visitor, 90)
			limited = errors.Is(err, ErrLimit)
			reply = r
		}
		switch {
		case reply != nil && reply.Text != "" && len(reply.Text) <= 400 && IsSafe(reply.Text, intents, verified, nil):
			draft, source = reply.Text, SourceLabel(reply, false)
		case reply != nil:
			rejected, source = truncate(reply.Text, 400), SourceLabel(reply, true)
		case limited:
			source = "offline rules (model rate limit reached)"
		default:
			source = SourceLabel(nil, false)
		}
	}
	step("draft reply", source)

	checks := CheckReply(draft, intents, verified, nil)
	passed := 0
	for _, c := range checks {
		if c.OK {
			passed++
		}
	}
	step("safety checks", fmt.Sprintf("%d/%d passed", passed, len(checks)))

	needsHuman := autonomy == "draft" || alwaysHuman[intent]
	actions := []Action{}
	for _, tool := range planned {
		t := Tools[tool]
		status := StatusWaiting
		if t.Risk == "urgent" || (autonomy == "low_risk" && t.Risk == "low") {
			status = StatusRan
		}
		actions = append(actions, Action{tool, t.Label, t.Risk, status})
	}
	if intent == "opt_out" {
		needsHuman = false
	}
	waiting := needsHuman
	for _, a := range actions {
		if a.Status == StatusWaiting {
			waiting = true
		}
	}
	var why string
	switch {
	case intent == "crisis":
		why = "Crisis: the clinician is paged immediately and a person owns the conversation. Fixed safety message only."
	case intent == "opt_out":
		why = "An opt-out is honoured at once, at every autonomy level."
	case alwaysHuman[intent]:
		why = "This kind of message always needs a person, at every autonomy level."
	case waiting:
		why = autonomyText(autonomy)
	default:
		why = "Low risk and every check passed."
	}
	if waiting {
		step("decide", "waits for a person")
	} else {
		step("decide", "sent (simulated)")
	}
	replyStatus := StatusSent
	if needsHuman {
		replyStatus = StatusWaiting
	}
	return Result{Member: memberID, Message: message, Intents: intents, Urgent: urgent, Memory: memory, Actions: actions,
		Reply: draft, Source: source, Rejected: rejected, Checks: checks, ReplyStatus: replyStatus, Why: why, Trace: trace}
}

func orNone(l []string) string {
	if len(l) == 0 {
		return "none"
	}
	return strings.Join(l, ", ")
}

func truncate(s string, n int) string {
	if len(s) > n {
		return s[:n]
	}
	return s
}
