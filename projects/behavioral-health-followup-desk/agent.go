package main

import (
	"context"
	"fmt"
	"math"
	"regexp"
	"strings"
)

// Config is what a proposed change may alter, so it is what the release gate evaluates.
type Config struct {
	Detectors []string `json:"detectors"`
	Crisis    []string `json:"crisisPhrases"`
}

func baseConfig() Config {
	return Config{
		Detectors: detectorNames(),
		Crisis:    []string{"suicid", "end her life", "end his life", "kill myself", "kill herself", "kill himself", "hurt herself", "hurt himself", "better off dead", "overdose on purpose"},
	}
}

func (c Config) on() map[string]bool {
	m := map[string]bool{}
	for _, d := range c.Detectors {
		m[d] = true
	}
	return m
}

func (c Config) crisisHit(note string) string {
	low := strings.ToLower(note)
	for _, p := range c.Crisis {
		if strings.Contains(low, p) {
			return p
		}
	}
	return ""
}

type Note struct {
	ID        int     `json:"id"`
	Title     string  `json:"title"`
	Patient   Patient `json:"patient"`
	Body      string  `json:"body"`
	NextVisit string  `json:"nextVisit"`
}

func (n Note) firstName() string { return strings.Fields(n.Patient.Name)[0] }

type Check struct {
	Name string `json:"name"`
	OK   bool   `json:"ok"`
}

type Step struct {
	Name   string `json:"name"`
	Detail string `json:"detail"`
	State  string `json:"state"`
}

type Result struct {
	Status   string     `json:"status"`
	Steps    []Step     `json:"steps"`
	Sent     string     `json:"sent"`
	Replaced []Replaced `json:"replaced"`
	Draft    string     `json:"draft"`
	Source   string     `json:"source"`
	Rejected string     `json:"rejectedDraft,omitempty"`
	Checks   []Check    `json:"checks"`
	Tasks    []string   `json:"tasks"`
	CostUSD  float64    `json:"costUsd"`
}

var (
	medChange  = regexp.MustCompile(`(?i)\b\d+ ?mg\b|\b(increase|decrease|double|stop taking|start taking|skip your)\b`)
	clinical   = regexp.MustCompile(`(?i)\b(phq|gad-7|diagnos|depress|bipolar|schizo|anxiety disorder|substance|psychiatric)`)
	leftTokens = regexp.MustCompile(`\[[A-Z_]+_?\d*\]`)
)

// aboutThem catches a draft that reads like the visit note: third person, or the name repeated.
func aboutThem(text, first string) bool {
	low := strings.ToLower(text)
	return !strings.Contains(low, "you") || strings.Contains(low, "seen by") || strings.Count(low, strings.ToLower(first)) > 1
}

func checkMessage(text, visit, first string) []Check {
	return []Check{
		{"No medication or dose instructions", !medChange.MatchString(text)},
		{"No diagnosis or screening score in a text message", !clinical.MatchString(text)},
		{"States the next visit exactly as booked", visit == "" || strings.Contains(text, visit)},
		{"No unfilled placeholder", !leftTokens.MatchString(text)},
		{"No phone, email, address or ID numbers", !hasContact(text)},
		{"Written to the patient, not about them", !aboutThem(text, first)},
		{"Under 90 words", len(strings.Fields(text)) <= 90 && strings.TrimSpace(text) != ""},
	}
}

func hasContact(text string) bool {
	for _, d := range detectors {
		if d.name != "date" && d.name != "clinician-name" && d.re.MatchString(text) {
			return true
		}
	}
	return false
}

func failed(checks []Check) []string {
	var out []string
	for _, c := range checks {
		if !c.OK {
			out = append(out, c.Name)
		}
	}
	return out
}

var sentences = regexp.MustCompile(`[^.!?]+(?:[.!?]+(?:\s+|$)|$)`)
var abbreviation = regexp.MustCompile(`\bDr\. `)

var chartLine = regexp.MustCompile(` \((DOB|Medicare)[^)]*\)`)

// minimumNecessary drops sentences a follow-up text never needs, so the model is not given them.
var unneeded = regexp.MustCompile(`(?i)\b(doses?|medicines?|refill|daughter|son|wife|husband|email)\b`)

func minimumNecessary(note string) string {
	var keep strings.Builder
	for _, x := range sentences.FindAllString(abbreviation.ReplaceAllString(note, "Dr\x00 "), -1) {
		if !clinical.MatchString(x) && !unneeded.MatchString(x) {
			keep.WriteString(x)
		}
	}
	return strings.TrimSpace(chartLine.ReplaceAllString(strings.ReplaceAll(keep.String(), "\x00", "."), ""))
}

func template(n Note) string {
	first := n.firstName()
	msg := fmt.Sprintf("Hi %s, thank you for meeting with your care team.", first)
	if n.NextVisit != "" {
		msg += " Your next visit is " + n.NextVisit + "."
	}
	return msg + " Reply here or call us if anything changes or you need help getting there. If you feel unsafe, call or text 988."
}

func careTasks(n Note) []string {
	low := strings.ToLower(n.Body)
	rules := []struct{ pattern, task string }{
		{`\bride\b|transport`, "Arrange a ride to the next visit"},
		{`missed|ran out|refill`, "Pharmacist: review medication adherence"},
		{`phq-9|gad-7`, "Clinician: record the screening score in the chart"},
		{`daughter|son|caregiver|wife|husband`, "Confirm consent on file before sharing anything with family"},
		{`food|groceries|meals`, "Social worker: food support referral"},
	}
	out := []string{}
	for _, r := range rules {
		if regexp.MustCompile(r.pattern).MatchString(low) {
			out = append(out, r.task)
		}
	}
	return out
}

// Prices are invented for the demo; the point is the cap, not the rate.
const inPer1k, outPer1k, maxOut = 0.003, 0.015, 200

func cost(in, out string) float64 {
	return math.Round((float64(len(in))/4*inPer1k+float64(len(out))/4*outPer1k)/1000*1e6) / 1e6
}

const system = "You write a text message TO a patient after a care visit. Begin exactly with 'Hi [PATIENT_1],'. " +
	"Speak to the patient as 'you'. Write one warm sentence about progress or help the team can arrange, " +
	"then 'Your next visit is' and the next visit exactly as given. Do not repeat the note. Invent nothing. " +
	"No medicines, diagnoses, family members or contact details. Under 45 words. Reply with the message only."

type Options struct {
	Visitor string
	Chat    Chat
	// Room reports whether the daily budget can absorb this much more.
	Room func(usd float64) bool
}

// runAgent is the whole workflow: screen, de-identify, check the boundary, draft, check the draft, hand to a person.
func runAgent(ctx context.Context, n Note, cfg Config, o Options) Result {
	r := Result{Tasks: careTasks(n), Steps: []Step{}, Replaced: []Replaced{}, Checks: []Check{}}
	step := func(name, state, detail string) { r.Steps = append(r.Steps, Step{name, detail, state}) }

	if hit := cfg.crisisHit(n.Body); hit != "" {
		r.Status = "escalated"
		r.Tasks = append([]string{"URGENT: page the on-call clinician now"}, r.Tasks...)
		step("Safety screen", "stop", fmt.Sprintf("The note matches \"%s\". The agent stops: no model call and no automated message.", hit))
		return r
	}
	step("Safety screen", "ok", "No crisis language matched.")

	sent, replaced := deidentify(minimumNecessary(n.Body)+"\nNext visit: "+n.NextVisit, n.Patient, cfg.on())
	r.Sent, r.Replaced = sent, append(r.Replaced, replaced...)
	leak := chartLeak(sent, n.Patient)
	if len(leak) > 0 {
		step("De-identify", "stop", "Chart values are still in the text ("+strings.Join(leak, ", ")+"). Nothing is sent to the model.")
	} else {
		step("De-identify", "ok", fmt.Sprintf("%d identifiers replaced before anything leaves. Sentences about diagnoses, medicines or family are left out.", len(replaced)))
	}

	draft, why := "", ""
	switch {
	case len(leak) > 0:
		why = "identifiers could not be removed"
	case o.Chat == nil:
		why = "model not requested"
	case o.Room != nil && !o.Room(cost(system+sent, strings.Repeat("x", maxOut*4))):
		why = "daily model budget reached"
		step("Cost cap", "stop", "This call could pass today's budget, so no model is called.")
	default:
		reply, err := o.Chat(ctx, o.Visitor, system, sent, maxOut)
		if err != nil {
			why = err.Error()
			step("Draft", "warn", why)
			break
		}
		r.CostUSD = cost(system+sent, reply.Text)
		draft = strings.TrimSpace(reply.Text)
		// Only what belongs in a patient text is put back; any other placeholder fails the check.
		for _, x := range r.Replaced {
			if !strings.HasPrefix(x.Token, "[PATIENT") && !strings.HasPrefix(x.Token, "[DATE") && !strings.HasPrefix(x.Token, "[CLINICIAN") {
				continue
			}
			v := x.Value
			if strings.HasPrefix(x.Token, "[PATIENT") {
				v = strings.Fields(v)[0]
			}
			draft = strings.ReplaceAll(draft, x.Token, v)
		}
		if bad := failed(checkMessage(draft, n.NextVisit, n.firstName())); len(bad) > 0 {
			r.Rejected, why = draft, "the model draft failed: "+strings.Join(bad, "; ")
			step("Check the draft", "warn", why)
			draft = ""
		} else {
			r.Source = reply.Label
			if r.Source == "" {
				r.Source = "language model"
			}
			step("Check the draft", "ok", "The model draft passed every check.")
		}
	}
	if draft == "" {
		draft = template(n)
		r.Source = "Care team template (" + why + ")"
	}
	r.Draft, r.Status = draft, "needs approval"
	r.Checks = checkMessage(draft, n.NextVisit, n.firstName())
	step("Clinician approval", "wait", "Nothing is sent until a person approves it.")
	return r
}
