package plan

var Disciplines = []string{"backend", "infra", "data"}

var Gates = []Gate{
	{"runbook", "Runbook written"},
	{"dashboards", "Dashboards and alerts live"},
	{"load", "Load test at 1.5x peak"},
	{"rollback", "Rollback drill passed"},
	{"oncall", "Two engineers trained for on-call"},
}

var startTeam = map[string]int{"backend": 7, "infra": 3, "data": 3}

var DefaultHires = map[string]int{"backend": 1, "infra": 1, "data": 1}

// Services are listed in the default takeover order.
var Services = []Service{
	{ID: "login", Name: "Login and sessions", Discipline: "backend", Holder: "Central platform team", PlayersBlocked: true,
		Effort: 1.5, RunLoad: 0.5, MonthlyUSD: 18000, Done: []string{"runbook", "dashboards", "load"}},
	{ID: "lobby", Name: "Lobby and party", Discipline: "backend", Holder: "Co-development partner", PlayersBlocked: true,
		Needs: []string{"login"}, Effort: 1.5, RunLoad: 0.5, MonthlyUSD: 12000, Done: []string{"runbook", "dashboards"}},
	{ID: "fleet", Name: "Match server fleet", Discipline: "infra", Holder: "Co-development partner", PlayersBlocked: true,
		Effort: 2, RunLoad: 1, MonthlyUSD: 140000, Done: []string{"dashboards"}},
	{ID: "matchmaking", Name: "Matchmaking", Discipline: "backend", Holder: "Co-development partner", PlayersBlocked: true,
		Needs: []string{"lobby", "fleet"}, Effort: 2.5, RunLoad: 1, MonthlyUSD: 31000, Done: []string{"runbook"}},
	{ID: "patch", Name: "Patch delivery", Discipline: "infra", Holder: "Central platform team", PlayersBlocked: true,
		Effort: 1, RunLoad: 0.5, MonthlyUSD: 52000, Done: []string{"runbook", "dashboards", "rollback"}},
	{ID: "store", Name: "Store and inventory", Discipline: "backend", Holder: "Co-development partner", PlayersBlocked: true,
		Needs: []string{"login"}, Effort: 2, RunLoad: 0.5, MonthlyUSD: 16000, Done: []string{"runbook", "dashboards"}},
	{ID: "metrics", Name: "Metrics and log pipeline", Discipline: "infra", Holder: "Central platform team",
		Effort: 1, RunLoad: 0.5, MonthlyUSD: 27000, Done: []string{"runbook", "dashboards", "oncall"}},
	{ID: "telemetry", Name: "Match telemetry", Discipline: "data", Holder: "Co-development partner",
		Effort: 1.5, RunLoad: 0.5, MonthlyUSD: 22000, Done: []string{"dashboards"}},
	{ID: "ranked", Name: "Ranked ladder", Discipline: "backend", Holder: "Co-development partner",
		Needs: []string{"matchmaking"}, Effort: 1.5, RunLoad: 0.5, MonthlyUSD: 9000, Done: []string{"runbook"}},
	{ID: "reports", Name: "Player reports and penalties", Discipline: "data", Holder: "Co-development partner",
		Needs: []string{"telemetry"}, Effort: 1.5, RunLoad: 0.5, MonthlyUSD: 11000},
	{ID: "chat", Name: "In-game chat", Discipline: "backend", Holder: "Central platform team",
		Needs: []string{"login"}, Effort: 1, RunLoad: 0.5, MonthlyUSD: 14000, Done: []string{"runbook", "dashboards", "load"}},
}
