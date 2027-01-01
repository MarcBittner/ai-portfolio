package lab

// Fault is one way a controller is disturbed at one of its writes.
type Fault string

const (
	Crash     Fault = "crash"     // the write lands, then the process dies
	ReplyLost Fault = "replyLost" // the write lands, the controller is told it timed out
	Refused   Fault = "refused"   // the write does not land, the controller is told so
	Freeze    Fault = "freeze"    // the process stops before the write, is replaced, and wakes later
	OldCache  Fault = "oldCache"  // the write lands, then one round reads a cache from before the change
)

var Faults = []Fault{Crash, ReplyLost, Refused, Freeze, OldCache}

// Settled is the wake point after the new leader has finished.
const Settled = -1

// Schedule is one disturbed run. The zero value is the undisturbed one.
type Schedule struct {
	Write int   `json:"write"` // 1-based write of the first controller; 0 disturbs nothing
	Fault Fault `json:"fault"`
	// Wake, for Freeze: the old leader wakes after this many writes of the new one.
	Wake int `json:"wake"`
	// SameOrder: a restarted controller works its queue in the order of the first one, else reversed.
	SameOrder bool `json:"sameOrder"`
}

type HarmKind string

const (
	Exposed  HarmKind = "exposed"  // one customer's data within reach of another
	Outage   HarmKind = "outage"   // a customer's server hit by a command that was not for it
	Double   HarmKind = "double"   // one server booked for two clusters
	Stranded HarmKind = "stranded" // a server lost to the fleet
	Stuck    HarmKind = "stuck"    // an order that is never finished
)

// worst first
var severity = map[HarmKind]int{Exposed: 0, Outage: 1, Double: 2, Stranded: 3, Stuck: 4}

type Harm struct {
	Kind HarmKind `json:"kind"`
	Text string   `json:"text"`
}
