package main

// Everything here is invented data for the simulation.

type Share struct {
	Name    string `json:"name"`
	Percent int    `json:"percent"`
}

type Incident struct {
	ID, Region, Endpoint string
	RPM                  int
	Onset                int     // minutes before the shift view opens
	Ratio                float64 // share of requests failing while unfixed
	Causes, Tenants      []Share
	Changes              []string
	Fix                  string
	Effect               map[string]float64 // action -> multiplier on Ratio
	Why                  map[string]string
	Finding, FollowUp    string
}

const baseline = 0.0002

var Actions = []struct {
	ID    string `json:"id"`
	Label string `json:"label"`
}{
	{"rollback", "Roll back the last deploy"},
	{"scale", "Add more pods"},
	{"restart", "Restart pods"},
	{"limit", "Rate limit the top tenant"},
	{"sms", "Switch to the backup SMS provider"},
}

var Incidents = []Incident{
	{
		ID: "eu-token", Region: "eu", Endpoint: "/oauth/token", RPM: 5200, Onset: 22, Ratio: 0.09,
		Causes:  []Share{{"database connection timeout", 91}, {"upstream reset", 6}, {"other", 3}},
		Tenants: []Share{{"northwind-travel", 14}, {"lumen-health", 12}, {"all others", 74}},
		Changes: []string{"24 minutes ago: token service deploy raised database connections per pod from 10 to 40"},
		Fix:     "rollback",
		Effect:  map[string]float64{"rollback": 0, "scale": 1.6, "restart": 1, "limit": 0.9, "sms": 1},
		Why: map[string]string{
			"rollback": "Connections per pod are back to 10 and the database accepts new ones again.",
			"scale":    "Every new pod opens 40 more connections. The database is now further past its limit.",
			"restart":  "Restarted pods open the same 40 connections each.",
			"limit":    "Failures are spread across tenants, so limiting one barely changes anything.",
			"sms":      "Token requests do not use SMS.",
		},
		Finding:  "A deploy raised database connections per pod. Total connections passed the database limit.",
		FollowUp: "Check pods x connections against the database limit in CI before a deploy ships.",
	},
	{
		ID: "us-mfa", Region: "us", Endpoint: "/mfa/challenge", RPM: 1400, Onset: 40, Ratio: 0.03,
		Causes:  []Share{{"SMS provider timeout", 88}, {"invalid phone number", 7}, {"other", 5}},
		Tenants: []Share{{"harbor-bank", 19}, {"field-ops", 11}, {"all others", 70}},
		Changes: []string{"No deploys in the last 24 hours", "45 minutes ago: SMS provider status page reported delayed delivery"},
		Fix:     "sms",
		Effect:  map[string]float64{"rollback": 1, "scale": 1, "restart": 1, "limit": 0.85, "sms": 0},
		Why: map[string]string{
			"rollback": "Nothing was deployed, so there is nothing to undo.",
			"scale":    "Pods are waiting on the provider. More pods wait too.",
			"restart":  "The provider is still slow after a restart.",
			"limit":    "One tenant is a small part of the failures.",
			"sms":      "Challenges now go through the backup provider and are delivering.",
		},
		Finding:  "The primary SMS provider was slow and challenge requests timed out waiting for it.",
		FollowUp: "Fail over automatically when provider timeouts pass 2% for 5 minutes.",
	},
	{
		ID: "ap-authorize", Region: "ap", Endpoint: "/authorize", RPM: 2600, Onset: 310, Ratio: 0.0085,
		Causes:  []Share{{"worker queue full", 83}, {"upstream reset", 9}, {"other", 8}},
		Tenants: []Share{{"pixel-arcade", 71}, {"orchard-retail", 6}, {"all others", 23}},
		Changes: []string{"No deploys in the last 24 hours", "5 hours ago: pixel-arcade sign-in attempts rose 9x, mostly wrong passwords"},
		Fix:     "limit",
		Effect:  map[string]float64{"rollback": 1, "scale": 0.8, "restart": 1, "limit": 0.02, "sms": 1},
		Why: map[string]string{
			"rollback": "Nothing was deployed, so there is nothing to undo.",
			"scale":    "A little more room, but the flood fills it.",
			"restart":  "The queue fills again within a minute.",
			"limit":    "The flood is capped at the edge and other tenants get workers again.",
			"sms":      "Authorize requests do not use SMS.",
		},
		Finding:  "One tenant was hit by password guessing that used up shared workers.",
		FollowUp: "Give each tenant its own request quota so one flood cannot starve the rest.",
	},
	{
		ID: "us-userinfo", Region: "us", Endpoint: "/userinfo", RPM: 3100, Onset: 3, Ratio: 0.03,
		Causes:  []Share{{"upstream reset", 100}},
		Tenants: []Share{{"all tenants", 100}},
		Changes: []string{"3 minutes ago: one node was drained for patching"},
	},
}
